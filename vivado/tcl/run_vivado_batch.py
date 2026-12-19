"""
Batch Vivado 2026.1 runner:
  1. Packages ps4_bitserial_top as a Vivado Custom IP (package_ip.tcl).
  2. Builds Zynq7 Block Design + runs Synth + Impl + Bitstream + hard DSP/Timing/Latch gates (build_bd_and_impl.tcl).
  3. Runs OOC PE-vs-MAC comparison (compare_mac_vivado.tcl) for area & power tables.
  4. Parses reports into reports/vivado_metrics.json.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
VIVADO_BAT = Path(r"E:\2026.1\Vivado\bin\vivado.bat")
REP_DIR = ROOT / "reports"


def _run_vivado(tcl_path: Path, log_path: Path, tcl_args: list[str] | None = None) -> str:
    if not VIVADO_BAT.exists():
        raise FileNotFoundError(f"Vivado not found at {VIVADO_BAT}")
    cmd = [
        str(VIVADO_BAT),
        "-mode",
        "batch",
        "-nojournal",
        "-log",
        str(log_path),
        "-source",
        str(tcl_path),
    ]
    if tcl_args:
        cmd += ["-tclargs"] + tcl_args
    print(f"[vivado] Running {tcl_path.name} {' '.join(tcl_args or [])} ...")
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, check=False)
    out = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"Vivado {tcl_path.name} failed (rc={proc.returncode}). Log: {log_path}\n{out[-3000:]}")
    return out


def _parse_util(rpt_path: Path) -> dict[str, dict]:
    txt = rpt_path.read_text(encoding="utf-8", errors="ignore")
    out: dict[str, dict] = {}
    patterns = {
        "LUT": r"\|\s*Slice LUTs\*?\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|",
        "FF": r"\|\s*Slice Registers\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|",
        "BRAM36": r"\|\s*Block RAM Tile\s*\|\s*([\d.]+)\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|",
        "DSP48": r"\|\s*DSPs\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|",
    }
    for k, pat in patterns.items():
        m = re.search(pat, txt)
        if m:
            out[k] = {
                "used": float(m.group(1)) if "." in m.group(1) else int(m.group(1)),
                "available": int(m.group(3)),
                "pct": float(m.group(4)),
            }
    return out


def _parse_timing(rpt_path: Path) -> dict[str, float]:
    txt = rpt_path.read_text(encoding="utf-8", errors="ignore")
    res: dict[str, float] = {}
    # Parse Design Timing Summary table
    m = re.search(
        r"WNS\(ns\)\s+TNS\(ns\)\s+.*?WHS\(ns\).*?\n\s*-+\s+-+.*?\n\s*([-\d.]+)\s+([-\d.]+)\s+\d+\s+\d+\s+([-\d.]+)",
        txt,
        re.DOTALL,
    )
    if m:
        wns = float(m.group(1))
        res["wns_ns"] = wns
        res["tns_ns"] = float(m.group(2))
        res["whs_ns"] = float(m.group(3))
        period = 10.0 - wns
        if period > 0:
            res["fmax_mhz"] = round(1000.0 / period, 2)
    return res


def _parse_power(rpt_path: Path) -> dict[str, float]:
    txt = rpt_path.read_text(encoding="utf-8", errors="ignore")
    res: dict[str, float] = {}
    for label, key in [
        (r"Total On-Chip Power \(W\)\s*\|\s*([\d.]+)", "total_w"),
        (r"Dynamic \(W\)\s*\|\s*([\d.]+)", "dynamic_w"),
        (r"Device Static \(W\)\s*\|\s*([\d.]+)", "static_w"),
        (r"PS7\s*\|\s*([\d.]+)", "ps7_w"),
    ]:
        m = re.search(label, txt)
        if m:
            res[key] = float(m.group(1))
    return res


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ooc-only", action="store_true", help="Skip package_ip/build_bd if already built; run OOC compare & parse all metrics")
    parser.add_argument("--ooc-tags", nargs="*", default=["bitserial_pe16", "mac_lut16", "mac_dsp16"], help="Which OOC tags to re-run")
    args = parser.parse_args()

    REP_DIR.mkdir(parents=True, exist_ok=True)
    tcl_dir = ROOT / "vivado" / "tcl"

    if not args.ooc_only:
        _run_vivado(tcl_dir / "package_ip.tcl", REP_DIR / "vivado_package_ip.log")
        _run_vivado(tcl_dir / "build_bd_and_impl.tcl", REP_DIR / "vivado_build_impl.log")

    for ooc_tag in args.ooc_tags:
        _run_vivado(
            tcl_dir / "compare_mac_vivado.tcl",
            REP_DIR / f"vivado_ooc_{ooc_tag}.log",
            tcl_args=[ooc_tag],
        )

    metrics = {
        "full_impl": {
            "util": _parse_util(REP_DIR / "vivado_impl_utilization.rpt"),
            "timing": _parse_timing(REP_DIR / "vivado_timing_summary.rpt"),
            "power": _parse_power(REP_DIR / "vivado_power.rpt"),
        },
        "ooc_bitserial_pe16": {
            "util": _parse_util(REP_DIR / "ooc_bitserial_pe16_util.rpt"),
            "timing": _parse_timing(REP_DIR / "ooc_bitserial_pe16_timing.rpt"),
            "power": _parse_power(REP_DIR / "ooc_bitserial_pe16_power.rpt"),
        },
        "ooc_mac_lut16": {
            "util": _parse_util(REP_DIR / "ooc_mac_lut16_util.rpt"),
            "timing": _parse_timing(REP_DIR / "ooc_mac_lut16_timing.rpt"),
            "power": _parse_power(REP_DIR / "ooc_mac_lut16_power.rpt"),
        },
        "ooc_mac_dsp16": {
            "util": _parse_util(REP_DIR / "ooc_mac_dsp16_util.rpt"),
            "timing": _parse_timing(REP_DIR / "ooc_mac_dsp16_timing.rpt"),
            "power": _parse_power(REP_DIR / "ooc_mac_dsp16_power.rpt"),
        },
    }
    (REP_DIR / "vivado_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("[vivado] Metrics parsed to reports/vivado_metrics.json")
    print(json.dumps(metrics, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
