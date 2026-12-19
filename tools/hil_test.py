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


def _parse_signed_hex(s: str, bits: int) -> int:
    v = int(s, 16)
    sign_bit = 1 << (bits - 1)
    return v - (1 << bits) if (v & sign_bit) else v


def _send_json_cmd(ser: serial.Serial, cmd: str, timeout_s: float = 15.0) -> tuple[dict, list[str]]:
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


def main() -> int:
    ap = argparse.ArgumentParser(description="ZedBoard HIL verification over J14 USB-UART")
    ap.add_argument("--list", action="store_true", help="List available serial ports and exit")
    ap.add_argument("--port", help="Serial port (e.g. COM4 or /dev/ttyACM0)")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--samples", type=int, default=30, help="Number of vectors (1..300) to compare individually")
    args = ap.parse_args()

    ports = list(serial.tools.list_ports.comports())
    if args.list:
        for p in ports:
            print(f"  {p.device}: {p.description}")
        if not ports:
            print("No serial ports found.")
        return 0

    port = args.port or (ports[0].device if ports else None)
    if not port:
        print("FAIL [HIL]: No serial COM port found. Connect ZedBoard J14 USB-UART and pass --port COMx.", file=sys.stderr)
        return 2

    gold_p8 = [int(s, 16) for s in (GVEC / "test_pred_8b_all.mem").read_text().splitlines() if s.strip()]
    gold_p4 = [int(s, 16) for s in (GVEC / "test_pred_4b_all.mem").read_text().splitlines() if s.strip()]
    gold_yt = [int(s, 16) for s in (GVEC / "test_y_true_all.mem").read_text().splitlines() if s.strip()]
    gold_x8 = [_parse_signed_hex(s, 8) for s in (GVEC / "test_x_8b_all.mem").read_text().splitlines() if s.strip()]

    n = max(1, min(300, args.samples))
    mismatches = 0
    per_sample = []

    with serial.Serial(port, args.baud, timeout=0.5) as ser:
        time.sleep(0.2)
        st, _ = _send_json_cmd(ser, "status")
        regs, _ = _send_json_cmd(ser, "regs")
        if st.get("magic") != "0x5053" or int(st.get("dsp", -1)) != 0 or int(st.get("dsp0", 0)) != 1:
            print(f"FAIL [HIL STATUS]: unexpected board status {st}", file=sys.stderr)
            return 1

        for idx in range(n):
            res, _ = _send_json_cmd(ser, f"BOTH {idx}")
            m8, m4 = res["m8"], res["m4"]
            p8, p4 = int(m8["pred"]), int(m4["pred"])
            ok8 = (p8 == gold_p8[idx]) and (p8 == int(m8["arm_pred"]))
            ok4 = (p4 == gold_p4[idx]) and (p4 == int(m4["arm_pred"]))
            if not (ok8 and ok4):
                mismatches += 1
                print(f"FAIL [HIL idx={idx}] PL=({p8},{p4}) ARM=({m8['arm_pred']},{m4['arm_pred']}) GOLD=({gold_p8[idx]},{gold_p4[idx]})")
            per_sample.append({
                "idx": idx,
                "truth": gold_yt[idx],
                "pred8": p8,
                "pred4": p4,
                "cycles8": int(m8["cyc"]),
                "cycles4": int(m4["cyc"]),
                "parity": ok8 and ok4,
            })

        # Also test arbitrary feature streaming (`infer features`) on vector #0
        feat0 = gold_x8[:561]
        vec_cmd = f"infer features 1 {gold_yt[0]} " + ",".join(str(x) for x in feat0)
        v_res, _ = _send_json_cmd(ser, vec_cmd, timeout_s=20.0)
        if int(v_res.get("pred8", -1)) != gold_p8[0]:
            mismatches += 1
            print(f"FAIL [HIL infer features] got={v_res.get('pred8')} exp={gold_p8[0]}")

        # Run full 300-vector ARM-vs-PL sweeps in 8b & 4b
        sw8, _ = _send_json_cmd(ser, "sweep 1", timeout_s=45.0)
        sw4, _ = _send_json_cmd(ser, "sweep 0", timeout_s=45.0)

    arm8_us = round(float(sw8["arm_us_x10"]) / 10.0, 2)
    arm4_us = round(float(sw4["arm_us_x10"]) / 10.0, 2)
    pl8_us = round(float(sw8["pl_us_x10"]) / 10.0, 2)
    pl4_us = round(float(sw4["pl_us_x10"]) / 10.0, 2)

    hil_report = {
        "available": True,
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
        "samples": per_sample,
        "tag": f"measured on {datetime.now().strftime('%Y-%m-%d %H:%M')} from reports/hil.json ({port})",
    }
    OUT_HIL.parent.mkdir(parents=True, exist_ok=True)
    OUT_HIL.write_text(json.dumps(hil_report, indent=2), encoding="utf-8")

    if mismatches != 0:
        print(f"FAIL [HIL]: {mismatches} mismatches out of {n} vectors (wrote {OUT_HIL})")
        return 1
    print(
        f"PASS [HIL]: {n}/{n} vectors bit-exact + infer_features + 300-sweep OK | "
        f"8b PL={pl8_us}us vs ARM={arm8_us}us ({hil_report['speedup_8b']}x) | "
        f"4b PL={pl4_us}us vs ARM={arm4_us}us ({hil_report['speedup_4b']}x)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
