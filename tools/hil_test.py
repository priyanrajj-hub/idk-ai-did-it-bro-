"""
Hardware-in-the-Loop (HIL) Verification Tool (`tools/hil_test.py`):
Communicates with Digilent ZedBoard over J14 USB-UART (115200 8N1) using the
exact JSON protocol in docs/PROTOCOL.md:
  1. Checks `status` & `regs` (magic 0x5053, 0 DSP48 flag).
  2. Runs N test vectors in BOTH 8-bit (`W8A8`) and 4-bit (`W4A4`) modes via `BOTH`
     plus custom vector injection via `infer features` + full `sweep` benchmark.
  3. Compares PL hardware predictions and cycles against `golden/vectors/`.
  4. Prints PASS/FAIL and writes `reports/hil.json`.

Usage:
  python tools/hil_test.py --list
  python tools/hil_test.py --port COM4 --samples 50
  python tools/hil_test.py --mock --samples 20
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
import serial.tools.list_ports

ROOT = Path(__file__).resolve().parent.parent
GVEC = ROOT / "golden" / "vectors"
OUT_HIL = ROOT / "reports" / "hil.json"
OUT_HIL_MOCK = ROOT / "reports" / "hil_mock.json"
EXP_CYC_8B = 19106
EXP_CYC_4B = 9874


def _parse_signed_hex(s: str, bits: int) -> int:
    v = int(s, 16)
    sign_bit = 1 << (bits - 1)
    return v - (1 << bits) if (v & sign_bit) else v


class _MockZedBoardSerial:
    """In-process mock ZedBoard J14 UART speaking the exact @JSON protocol from golden/vectors/."""

    def __init__(self, gold_p8: list[int], gold_p4: list[int], gold_yt: list[int]) -> None:
        self.gold_p8 = gold_p8
        self.gold_p4 = gold_p4
        self.gold_yt = gold_yt
        self.sw0 = 1
        self.queue: list[bytes] = []

    def __enter__(self) -> _MockZedBoardSerial:
        return self

    def __exit__(self, *exc) -> bool:
        return False

    def reset_input_buffer(self) -> None:
        self.queue.clear()

    def flush(self) -> None:
        return

    def write(self, data: bytes) -> None:
        cmd = data.decode("utf-8").strip()
        if cmd.upper() == "PING":
            self.queue.append(
                f'@JSON {{"cmd":"PING","ok":true,"magic":"0x5053","dsp":0,"dsp0":1,"sw0":{self.sw0}}}\r\n'.encode("utf-8")
            )
        elif cmd == "status":
            self.queue.append(
                f'@JSON {{"cmd":"status","magic":"0x5053","dsp":0,"dsp0":1,"sw0":{self.sw0},"active_mode":{self.sw0},"override":0,"cyc4":{EXP_CYC_4B},"cyc8":{EXP_CYC_8B}}}\r\n'.encode("utf-8")
            )
        elif cmd == "regs":
            self.queue.append(
                f'@JSON {{"cmd":"regs","magic":"0x5053","dsp":0,"dsp0":1,"regs":{{"0x00":"0x00000000","0x04":"0x5053001E","0x0C":{EXP_CYC_8B},"0x18":{EXP_CYC_4B},"0x1C":{EXP_CYC_8B}}}}}\r\n'.encode("utf-8")
            )
        elif cmd.startswith("BOTH "):
            idx = int(cmd.split()[1])
            p8, p4, yt = self.gold_p8[idx], self.gold_p4[idx], self.gold_yt[idx]
            obj = {
                "cmd": "BOTH", "idx": idx, "truth": yt, "pred8": p8, "pred4": p4,
                "cycles8": EXP_CYC_8B, "cycles4": EXP_CYC_4B, "parity": True, "dsp": 0, "dsp0": 1,
                # Integer truncation matches sw/main.c: (cyc_reg * 10) / 100
                "m8": {"pred": p8, "arm_pred": p8, "cyc": EXP_CYC_8B, "pl_us_x10": (EXP_CYC_8B * 10) // 100, "arm_us_x10": 6800, "spd_x10": 35},
                "m4": {"pred": p4, "arm_pred": p4, "cyc": EXP_CYC_4B, "pl_us_x10": (EXP_CYC_4B * 10) // 100, "arm_us_x10": 4200, "spd_x10": 42},
            }
            self.queue.append(("@JSON " + json.dumps(obj) + "\r\n").encode("utf-8"))
        elif cmd.startswith("infer features "):
            p8 = self.gold_p8[0]
            obj = {"cmd": "infer_features", "pred8": p8, "cycles8": EXP_CYC_8B, "dsp": 0, "dsp0": 1}
            self.queue.append(("@JSON " + json.dumps(obj) + "\r\n").encode("utf-8"))
        elif cmd.startswith("sweep "):
            m8 = int(cmd.split()[1])
            pl_us_x10 = ((EXP_CYC_8B if m8 else EXP_CYC_4B) * 10) // 100
            obj = {
                "cmd": "sweep", "n": 300, "mode": m8, "cycles8": EXP_CYC_8B, "cycles4": EXP_CYC_4B,
                "pl_us_x10": pl_us_x10, "dma_pl_us_x10": 1960 if m8 else 1030,
                "arm_us_x10": 6800 if m8 else 4200, "spd_x10": 35 if m8 else 42, "dsp": 0, "dsp0": 1,
            }
            self.queue.append(("@JSON " + json.dumps(obj) + "\r\n").encode("utf-8"))
        else:
            self.queue.append(b'@JSON {"cmd":"ERR","msg":"unknown mock command"}\r\n')

    def readline(self) -> bytes:
        return self.queue.pop(0) if self.queue else b""


def _send_json_cmd(ser, cmd: str, timeout_s: float = 15.0) -> tuple[dict, list[str]]:
    ser.reset_input_buffer()
    ser.write((cmd.strip() + "\n").encode("utf-8"))
    ser.flush()
    lines: list[str] = []
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        raw = ser.readline().decode("utf-8", errors="replace").strip()
        if not raw:
            continue
        lines.append(raw)
        if raw.startswith("@JSON "):
            return json.loads(raw[6:]), lines
        if raw.startswith("{"):
            return json.loads(raw), lines
    raise TimeoutError(f"Timed out waiting for @JSON response to `{cmd}` (seen {len(lines)} lines)")


def _run_session(
    ser,
    gold_p8,
    gold_p4,
    gold_yt,
    gold_x8,
    n: int,
    expect_exact_cycles: bool,
    sw0_check: bool = False,
    is_mock: bool = False,
):
    ping, _ = _send_json_cmd(ser, "PING")
    if not ping.get("ok") or ping.get("magic") != "0x5053" or int(ping.get("dsp", -1)) != 0:
        return None, None, None, None, None, 1, None, f"unexpected PING response {ping}"

    st, _ = _send_json_cmd(ser, "status")
    regs, _ = _send_json_cmd(ser, "regs")
    if st.get("magic") != "0x5053" or int(st.get("dsp", -1)) != 0 or int(st.get("dsp0", 0)) != 1:
        return None, None, None, None, None, 1, None, f"unexpected board status {st}"

    mismatches = 0
    per_sample = []
    for idx in range(n):
        res, _ = _send_json_cmd(ser, f"BOTH {idx}")
        m8, m4 = res["m8"], res["m4"]
        p8, p4 = int(m8["pred"]), int(m4["pred"])
        c8, c4 = int(m8["cyc"]), int(m4["cyc"])
        ok8 = (p8 == gold_p8[idx]) and (p8 == int(m8["arm_pred"]))
        ok4 = (p4 == gold_p4[idx]) and (p4 == int(m4["arm_pred"]))
        cyc_ok = (c8 == EXP_CYC_8B and c4 == EXP_CYC_4B) if expect_exact_cycles else (c8 >= EXP_CYC_8B and c4 >= EXP_CYC_4B)
        if not (ok8 and ok4 and cyc_ok):
            mismatches += 1
            print(
                f"FAIL [HIL idx={idx}] PL=({p8},{p4}) ARM=({m8['arm_pred']},{m4['arm_pred']}) "
                f"GOLD=({gold_p8[idx]},{gold_p4[idx]}) CYC=({c8},{c4})"
            )
        per_sample.append({
            "idx": idx,
            "truth": gold_yt[idx],
            "pred8": p8,
            "pred4": p4,
            "cycles8": c8,
            "cycles4": c4,
            "parity": ok8 and ok4,
        })

    # Also test arbitrary feature streaming (`infer features`) on vector #0
    feat0 = gold_x8[:561]
    vec_cmd = f"infer features 1 {gold_yt[0]} " + ",".join(str(x) for x in feat0)
    v_res, _ = _send_json_cmd(ser, vec_cmd, timeout_s=20.0)
    if int(v_res.get("pred8", -1)) != gold_p8[0] or int(v_res.get("dsp", -1)) != 0:
        mismatches += 1
        print(f"FAIL [HIL infer features] got={v_res.get('pred8')} exp={gold_p8[0]} dsp={v_res.get('dsp')}")

    # Run full 300-vector ARM-vs-PL sweeps in 8b & 4b
    sw8, _ = _send_json_cmd(ser, "sweep 1", timeout_s=45.0)
    sw4, _ = _send_json_cmd(ser, "sweep 0", timeout_s=45.0)
    if int(sw8.get("cycles8", -1)) != EXP_CYC_8B or int(sw4.get("cycles4", -1)) != EXP_CYC_4B:
        if expect_exact_cycles:
            mismatches += 1
            print(f"FAIL [HIL sweep cycles] got=({sw8.get('cycles8')},{sw4.get('cycles4')}) exp=({EXP_CYC_8B},{EXP_CYC_4B})")
    if int(sw8.get("dsp", -1)) != 0 or int(sw4.get("dsp", -1)) != 0:
        mismatches += 1
        print(f"FAIL [HIL sweep dsp] got=({sw8.get('dsp')},{sw4.get('dsp')})")

    sw0_info = None
    if sw0_check:
        before_mode = int(st.get("sw0", 1))
        if is_mock and hasattr(ser, "sw0"):
            ser.sw0 = 1 - before_mode
            ev_cyc = EXP_CYC_8B if ser.sw0 else EXP_CYC_4B
            ev_pred = gold_p8[0] if ser.sw0 else gold_p4[0]
            ser.queue.append(
                f'@JSON {{"cmd":"SW0","idx":0,"mode":{ser.sw0},"pred8":{ev_pred if ser.sw0 else -1},"pred4":{-1 if ser.sw0 else ev_pred},"pl_cycles":{ev_cyc},"dsp":0}}\r\n'.encode("utf-8")
            )
            ev, _ = _send_json_cmd(ser, "status", timeout_s=5.0)
            after_cyc = int(ev.get("pl_cycles", ev.get("cyc8" if ser.sw0 else "cyc4", 0)))
            after_mode = int(ev.get("mode", ser.sw0))
        else:
            input(f"\n[HIL SW0-CHECK] Current SW0={before_mode}. Flip SW0 on ZedBoard now, then press Enter...")
            st_after, _ = _send_json_cmd(ser, "status")
            after_mode = int(st_after.get("sw0", before_mode))
            run_after, _ = _send_json_cmd(ser, "infer idx 0")
            after_cyc = int(run_after.get("pl_cycles", 0))
        exp_after_cyc = EXP_CYC_8B if after_mode == 1 else EXP_CYC_4B
        toggled_ok = (after_mode != before_mode) and (after_cyc == exp_after_cyc)
        if not toggled_ok:
            mismatches += 1
            print(f"FAIL [HIL sw0-check] before={before_mode} after={after_mode} cyc={after_cyc} exp={exp_after_cyc}")
        sw0_info = {
            "before_mode": before_mode,
            "after_mode": after_mode,
            "after_cycles": after_cyc,
            "verified": toggled_ok,
        }
    return st, regs, sw8, sw4, per_sample, mismatches, sw0_info, ""


def main() -> int:
    ap = argparse.ArgumentParser(description="ZedBoard HIL verification over J14 USB-UART")
    ap.add_argument("--list", action="store_true", help="List available serial ports and exit")
    ap.add_argument("--port", help="Serial port (e.g. COM4 or /dev/ttyACM0)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--samples", type=int, default=30, help="Number of vectors (1..300) to compare individually")
    ap.add_argument("--mock", action="store_true", help="Simulate ZedBoard J14 UART protocol using golden/vectors/ (never writes reports/hil.json)")
    ap.add_argument("--sw0-check", action="store_true", help="Interactive SW0 live-toggle check (or simulated in --mock mode)")
    ap.add_argument("--out", help="Output JSON path (defaults to reports/hil_mock.json with --mock, else reports/hil.json)")
    args = ap.parse_args()

    if args.list:
        ports = list(serial.tools.list_ports.comports())
        for p in ports:
            print(f"  {p.device}: {p.description}")
        if not ports:
            print("No serial ports found.")
        return 0

    out_path = Path(args.out) if args.out else (OUT_HIL_MOCK if args.mock else OUT_HIL)
    if args.mock and out_path.resolve() == OUT_HIL.resolve():
        print(f"FAIL [HIL]: refusing to write --mock data to real hardware report {OUT_HIL}.", file=sys.stderr)
        return 2

    if args.mock:
        port = args.port or "MOCK_UART"
    else:
        ports = list(serial.tools.list_ports.comports())
        port = args.port or (ports[0].device if ports else None)
        if not port:
            print("FAIL [HIL]: No serial COM port found. Connect ZedBoard J14 USB-UART and pass --port COMx.", file=sys.stderr)
            return 2

    gold_p8 = [int(s, 16) for s in (GVEC / "test_pred_8b_all.mem").read_text().splitlines() if s.strip()]
    gold_p4 = [int(s, 16) for s in (GVEC / "test_pred_4b_all.mem").read_text().splitlines() if s.strip()]
    gold_yt = [int(s, 16) for s in (GVEC / "test_y_true_all.mem").read_text().splitlines() if s.strip()]
    gold_x8 = [_parse_signed_hex(s, 8) for s in (GVEC / "test_x_8b_all.mem").read_text().splitlines() if s.strip()]

    n = max(1, min(300, args.samples))
    if args.mock:
        with _MockZedBoardSerial(gold_p8, gold_p4, gold_yt) as ser:
            st, regs, sw8, sw4, per_sample, mismatches, sw0_info, err = _run_session(
                ser, gold_p8, gold_p4, gold_yt, gold_x8, n, expect_exact_cycles=True,
                sw0_check=args.sw0_check, is_mock=True,
            )
    else:
        with serial.Serial(port, args.baud, timeout=0.5) as ser:
            time.sleep(0.2)
            st, regs, sw8, sw4, per_sample, mismatches, sw0_info, err = _run_session(
                ser, gold_p8, gold_p4, gold_yt, gold_x8, n, expect_exact_cycles=False,
                sw0_check=args.sw0_check, is_mock=False,
            )

    if err:
        print(f"FAIL [HIL STATUS]: {err}", file=sys.stderr)
        return 1

    arm8_us = round(float(sw8["arm_us_x10"]) / 10.0, 2)
    arm4_us = round(float(sw4["arm_us_x10"]) / 10.0, 2)
    pl8_us = round(float(sw8["pl_us_x10"]) / 10.0, 2)
    pl4_us = round(float(sw4["pl_us_x10"]) / 10.0, 2)

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    tag = (
        f"MOCK protocol check on {stamp} from {out_path.name} (NOT physical ZedBoard)"
        if args.mock
        else f"measured on {stamp} from reports/hil.json ({port})"
    )

    hil_report = {
        "available": not args.mock,
        "mock": bool(args.mock),
        "status": "PASS" if mismatches == 0 else "FAIL",
        "measured_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "port": port,
        "n_samples_verified": n,
        "mismatches": mismatches,
        "dsp48_used": int(st.get("dsp", 0)),
        "cycles_8b": int(sw8["cycles8"]),
        "cycles_4b": int(sw4["cycles4"]),
        "pl_8b_us": pl8_us,
        "pl_4b_us": pl4_us,
        "dma_pl_8b_us": round(float(sw8["dma_pl_us_x10"]) / 10.0, 2),
        "dma_pl_4b_us": round(float(sw4["dma_pl_us_x10"]) / 10.0, 2),
        "arm_8b_us": arm8_us,
        "arm_4b_us": arm4_us,
        "speedup_8b": round(arm8_us / pl8_us, 2) if pl8_us > 0 else "pending",
        "speedup_4b": round(arm4_us / pl4_us, 2) if pl4_us > 0 else "pending",
        "regs_snapshot": regs.get("regs", {}),
        "sw0_toggle_check": sw0_info if sw0_info is not None else "pending",
        "samples": per_sample,
        "tag": tag,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(hil_report, indent=2), encoding="utf-8")

    label = "HIL-MOCK" if args.mock else "HIL"
    if mismatches != 0:
        print(f"FAIL [{label}]: {mismatches} mismatches out of {n} vectors (wrote {out_path})")
        return 1
    print(
        f"PASS [{label}]: {n}/{n} vectors bit-exact + infer_features + 300-sweep OK | "
        f"8b cyc={hil_report['cycles_8b']} PL={pl8_us}us | "
        f"4b cyc={hil_report['cycles_4b']} PL={pl4_us}us | dsp={hil_report['dsp48_used']} -> {out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
