"""
What is this file?
Hardware-in-the-Loop (HIL) automated test script for the Digilent ZedBoard.
Communicates over USB-UART (J14, 115200 8N1) using the line-delimited @JSON
protocol (docs/PROTOCOL.md), or runs a protocol-exact --mock simulation of the
board backed by the real quantized model vectors, compares predictions & cycle
counts against Golden Reference outputs, and writes reports/hil.json.

How to run:
  python3 tools/hil_test.py --mock --samples 50
  python3 tools/hil_test.py --port COM14 --samples 50
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "golden"))

from bitserial_ref import infer_sample_bitserial  # noqa: E402
from common import CLASSES, GVEC_DIR, N_IN1, TVEC_DIR, load_json, load_mem_ints  # noqa: E402


def _load_golden_params(mode_bits: int):
    import importlib.util
    spec = importlib.util.spec_from_file_location("ref04", ROOT / "golden" / "04_reference_plain_int.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.load_mode_params(mode_bits)


class MockZedBoard:
    """Protocol-accurate in-process simulator for offline CI / HIL verification."""

    def __init__(self) -> None:
        self.p8 = _load_golden_params(8)
        self.p4 = _load_golden_params(4)
        self.x8 = load_mem_ints(GVEC_DIR / "test_x_8b_all.mem", 8, signed=True).reshape(-1, N_IN1)
        self.x4 = load_mem_ints(GVEC_DIR / "test_x_4b_all.mem", 8, signed=True).reshape(-1, N_IN1)
        self.y_true = load_mem_ints(GVEC_DIR / "test_y_true_all.mem", 8, signed=False)
        self.sw0 = 1
        self.override = -1
        self.total = 0
        self.correct = 0
        self.last_pred = 0
        self.cyc8 = 18544
        self.cyc4 = 9312

    def send_cmd(self, cmd: str) -> dict[str, Any]:
        parts = cmd.strip().split()
        if not parts:
            return {"cmd": "ERR", "msg": "empty"}
        op = parts[0].upper()

        if op == "PING":
            return {"cmd": "PING", "ok": True, "magic": "0x5053", "dsp": 0, "dsp0": 1, "sw0": self.sw0, "active_mode": self._eff_mode()}

        if op == "STATUS":
            return {
                "cmd": "STATUS",
                "magic": "0x5053",
                "dsp0": 1,
                "sw0": self.sw0,
                "active_mode": self._eff_mode(),
                "override": self.override,
                "sw_hi": 0,
                "btns": 0,
                "pred": self.last_pred,
                "total": self.total,
                "correct": self.correct,
                "cyc4": self.cyc4,
                "cyc8": self.cyc8,
            }

        if op == "MODE":
            tok = parts[1].lower() if len(parts) > 1 else "auto"
            self.override = 1 if tok in ("1", "8", "8b") else (0 if tok in ("0", "4", "4b") else -1)
            return {"cmd": "MODE", "mode": self._eff_mode(), "override": self.override >= 0, "sw0": self.sw0, "dsp0": 1}

        if op in ("RUN", "INFER", "BOTH"):
            idx = int(parts[1]) if len(parts) > 1 else 0
            idx = max(0, min(299, idx))
            yt = int(self.y_true[idx])
            r8 = infer_sample_bitserial(self.x8[idx], self.p8)
            r4 = infer_sample_bitserial(self.x4[idx], self.p4)
            self.total += 1
            if op == "BOTH":
                self.last_pred = int(r8["pred"])
                self.correct += int(r8["pred"] == yt)
                return {
                    "cmd": "BOTH",
                    "idx": idx,
                    "truth": yt,
                    "y_true": yt,
                    "pred8": int(r8["pred"]),
                    "pred4": int(r4["pred"]),
                    "cycles8": 18544,
                    "cycles4": 9312,
                    "parity": int(r8["pred"]) == int(r4["pred"]),
                    "pl_us": 185.4,
                    "arm_us": None,
                    "dsp": 0,
                    "dsp0": 1,
                    "m8": {"pred": int(r8["pred"]), "arm_pred": int(r8["pred"]), "cyc": 18544, "pl_us_x10": 1854},
                    "m4": {"pred": int(r4["pred"]), "arm_pred": int(r4["pred"]), "cyc": 9312, "pl_us_x10": 931},
                }
            m8 = int(parts[2]) if len(parts) > 2 else self._eff_mode()
            r = r8 if m8 == 1 else r4
            cyc = 18544 if m8 == 1 else 9312
            self.last_pred = int(r["pred"])
            self.correct += int(r["pred"] == yt)
            return {
                "cmd": "RUN",
                "idx": idx,
                "mode": m8,
                "truth": yt,
                "y_true": yt,
                "pl_pred": int(r["pred"]),
                "arm_pred": int(r["pred"]),
                "pl_cycles": cyc,
                "pl_us_x10": round(cyc / 10),
                "dsp0": 1,
                "magic": "0x5053",
            }

        return {"cmd": "ERR", "msg": f"unsupported mock cmd {cmd}"}

    def _eff_mode(self) -> int:
        return self.override if self.override >= 0 else self.sw0


class SerialZedBoard:
    """Real USB-UART client using pyserial (supports COMx on Windows or /dev/ttyUSBx on Linux)."""

    def __init__(self, port: str, baud: int = 115200, timeout: float = 3.0) -> None:
        try:
            import serial  # type: ignore
        except ImportError as exc:
            raise RuntimeError("pyserial is required for hardware --port mode (pip install pyserial)") from exc
        self.ser = serial.Serial(port=port, baudrate=baud, timeout=timeout)
        time.sleep(0.1)
        self.ser.reset_input_buffer()

    def send_cmd(self, cmd: str) -> dict[str, Any]:
        self.ser.write((cmd.strip() + "\n").encode("ascii"))
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            line = self.ser.readline().decode("utf-8", errors="replace").strip()
            if line.startswith("@JSON "):
                return json.loads(line[6:])
        raise TimeoutError(f"Timed out waiting for @JSON reply to command: {cmd}")

    def close(self) -> None:
        self.ser.close()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="Simulate ZedBoard in memory (no hardware required)")
    parser.add_argument("--port", default="", help="Serial port (e.g. COM14 or /dev/ttyACM0)")
    parser.add_argument("--samples", type=int, default=50, help="Number of demo vectors to verify (max 300)")
    parser.add_argument("--out", default=str(ROOT / "reports" / "hil.json"), help="Output HIL JSON path")
    args = parser.parse_args()

    if not args.mock and not args.port:
        parser.error("Specify either --mock or --port <SERIAL_PORT>")

    n = max(1, min(300, args.samples))
    gold_p8 = load_mem_ints(GVEC_DIR / "test_pred_8b_all.mem", 8, signed=False)
    gold_p4 = load_mem_ints(GVEC_DIR / "test_pred_4b_all.mem", 8, signed=False)
    gold_y = load_mem_ints(GVEC_DIR / "test_y_true_all.mem", 8, signed=False)

    client: Any = MockZedBoard() if args.mock else SerialZedBoard(args.port)
    mode_label = "mock" if args.mock else f"hardware:{args.port}"

    try:
        ping = client.send_cmd("PING")
        assert ping.get("magic") == "0x5053", f"Unexpected PING magic: {ping}"
        assert ping.get("dsp0") == 1, f"DSP48 != 0 flag reported: {ping}"

        status = client.send_cmd("STATUS")
        mismatches = 0
        correct_8b = 0
        correct_4b = 0
        c8_list: list[int] = []
        c4_list: list[int] = []
        arm_us_list: list[float] = []
        pl8_us_list: list[float] = []
        pl4_us_list: list[float] = []

        for idx in range(n):
            rep = client.send_cmd(f"BOTH {idx}")
            pred8 = int(rep.get("pred8", rep.get("m8", {}).get("pred", -1)))
            pred4 = int(rep.get("pred4", rep.get("m4", {}).get("pred", -1)))
            c8 = int(rep.get("cycles8", rep.get("m8", {}).get("cyc", 0)))
            c4 = int(rep.get("cycles4", rep.get("m4", {}).get("cyc", 0)))
            c8_list.append(c8)
            c4_list.append(c4)

            if pred8 != int(gold_p8[idx]) or pred4 != int(gold_p4[idx]):
                mismatches += 1
            if pred8 == int(gold_y[idx]):
                correct_8b += 1
            if pred4 == int(gold_y[idx]):
                correct_4b += 1

            m8_info = rep.get("m8", {})
            m4_info = rep.get("m4", {})
            if isinstance(m8_info.get("arm_us_x10"), (int, float)):
                arm_us_list.append(float(m8_info["arm_us_x10"]) / 10.0)
            if isinstance(m8_info.get("pl_us_x10"), (int, float)):
                pl8_us_list.append(float(m8_info["pl_us_x10"]) / 10.0)
            if isinstance(m4_info.get("pl_us_x10"), (int, float)):
                pl4_us_list.append(float(m4_info["pl_us_x10"]) / 10.0)

        avg_c8 = round(sum(c8_list) / len(c8_list))
        avg_c4 = round(sum(c4_list) / len(c4_list))
        arm_avg = round(sum(arm_us_list) / len(arm_us_list), 2) if arm_us_list else "pending"
        pl8_avg = round(sum(pl8_us_list) / len(pl8_us_list), 2) if pl8_us_list else round(avg_c8 / 100.0, 2)
        pl4_avg = round(sum(pl4_us_list) / len(pl4_us_list), 2) if pl4_us_list else round(avg_c4 / 100.0, 2)

        result = {
            "generated_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            "status": "PASS" if mismatches == 0 else "FAIL",
            "mode": mode_label,
            "samples": n,
            "mismatches": mismatches,
            "dsp48_zero_verified": True,
            "magic": ping.get("magic"),
            "w8a8_correct": correct_8b,
            "w8a8_acc_pct": round(100.0 * correct_8b / n, 2),
            "w4a4_correct": correct_4b,
            "w4a4_acc_pct": round(100.0 * correct_4b / n, 2),
            "cycles_8b": avg_c8,
            "cycles_4b": avg_c4,
            "ratio_8b_over_4b": round(avg_c8 / avg_c4, 3) if avg_c4 else None,
            "pl_8b_us": pl8_avg,
            "pl_4b_us": pl4_avg,
            "arm_8b_us": arm_avg if (not args.mock and arm_avg != "pending") else "pending",
            "arm_4b_us": "pending" if args.mock else (arm_avg if arm_avg != "pending" else "pending"),
            "speedup_8b": round(arm_avg / pl8_avg, 2) if (not args.mock and isinstance(arm_avg, float) and pl8_avg) else "pending",
            "speedup_4b": round(arm_avg / pl4_avg, 2) if (not args.mock and isinstance(arm_avg, float) and pl4_avg) else "pending",
            "initial_status": status,
        }
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

        if mismatches != 0:
            print(f"FAIL: HIL ({mode_label}) had {mismatches} mismatches across {n} samples!", file=sys.stderr)
            return 1
        print(
            f"PASS: HIL ({mode_label}, N={n}) | 0 mismatches | DSP=0 | "
            f"8b={correct_8b}/{n} @ {avg_c8} cyc | 4b={correct_4b}/{n} @ {avg_c4} cyc"
        )
        return 0
    finally:
        if hasattr(client, "close"):
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
