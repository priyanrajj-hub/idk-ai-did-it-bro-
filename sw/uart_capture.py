"""
Live UART capture & benchmark parser for Digilent ZedBoard J14 (115200 8N1).
Streams UART console output to terminal, logs to reports/uart_demo.log,
and extracts measured PL vs ARM latencies into reports/arm_uart_measured.json.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import serial
import serial.tools.list_ports

ROOT = Path(__file__).resolve().parent.parent


def list_ports() -> None:
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("No serial COM ports detected.")
        return
    for p in ports:
        print(f"  {p.device}: {p.description}")


def parse_summary(text: str) -> dict | None:
    m8 = re.search(
        r"8-bit \(W8A8\):.*?PL=(\d+) cyc \(([\d.]+)us\).*?DMA\+PL=([\d.]+)us.*?ARM=([\d.]+)us",
        text,
    )
    m4 = re.search(
        r"4-bit \(W4A4\):.*?PL=(\d+) cyc \(([\d.]+)us\).*?DMA\+PL=([\d.]+)us.*?ARM=([\d.]+)us",
        text,
    )
    if m8 and m4:
        pl8, arm8 = float(m8.group(2)), float(m8.group(4))
        pl4, arm4 = float(m4.group(2)), float(m4.group(4))
        return {
            "source": "zedboard_boot_summary",
            "pl_8b_cycles": int(m8.group(1)),
            "pl_8b_us": pl8,
            "dma_pl_8b_us": float(m8.group(3)),
            "arm_8b_us": arm8,
            "speedup_8b": round(arm8 / pl8, 2) if pl8 > 0 else 0.0,
            "pl_4b_cycles": int(m4.group(1)),
            "pl_4b_us": pl4,
            "dma_pl_4b_us": float(m4.group(3)),
            "arm_4b_us": arm4,
            "speedup_4b": round(arm4 / pl4, 2) if pl4 > 0 else 0.0,
        }
    # Fallback: check for @JSON {"cmd":"BOTH",...} line
    for ln in reversed(text.splitlines()):
        if ln.startswith("@JSON "):
            try:
                obj = json.loads(ln[6:])
                if obj.get("cmd") == "BOTH":
                    m8j, m4j = obj["m8"], obj["m4"]
                    return {
                        "source": "zedboard_json_both",
                        "pl_8b_cycles": int(m8j["cyc"]),
                        "pl_8b_us": round(m8j["pl_us_x10"] / 10.0, 2),
                        "arm_8b_us": round(m8j["arm_us_x10"] / 10.0, 2),
                        "speedup_8b": round(m8j["spd_x10"] / 10.0, 2),
                        "pl_4b_cycles": int(m4j["cyc"]),
                        "pl_4b_us": round(m4j["pl_us_x10"] / 10.0, 2),
                        "arm_4b_us": round(m4j["arm_us_x10"] / 10.0, 2),
                        "speedup_4b": round(m4j["spd_x10"] / 10.0, 2),
                    }
            except Exception:
                pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", help="Serial port (e.g. COM4 or /dev/ttyACM0)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args()

    if args.list or not args.port:
        print("Available serial ports:")
        list_ports()
        if not args.port:
            return 0

    log_path = ROOT / "reports" / "uart_demo.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    captured: list[str] = []

    print(f"Listening on {args.port} @ {args.baud} 8N1 (Ctrl+C to stop)...")
    try:
        with serial.Serial(args.port, args.baud, timeout=0.5) as ser:
            while True:
                line = ser.readline().decode("utf-8", errors="replace")
                if line:
                    sys.stdout.write(line)
                    sys.stdout.flush()
                    captured.append(line)
                    full_txt = "".join(captured)
                    parsed = parse_summary(full_txt)
                    if parsed:
                        (ROOT / "reports" / "arm_uart_measured.json").write_text(
                            json.dumps(parsed, indent=2), encoding="utf-8"
                        )
    except KeyboardInterrupt:
        log_path.write_text("".join(captured), encoding="utf-8")
        print(f"\nSaved UART capture to {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
