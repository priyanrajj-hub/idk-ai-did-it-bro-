"""
Yosys synth_xilinx verification check for ps4_bitserial_top and mac_baseline_ref.
Verifies:
  1. Zero DSP48E1 slices in ps4_bitserial_top
  2. Zero inferred latches (no LDCE/LDPE cells)
  3. Compares LUT/FF/BRAM/DSP area against conventional MAC baseline (LUT-MAC & DSP-MAC)
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
YOSYS_EXE = (
    Path(r"C:\Users\PRIYANRAJ J\.gemini\antigravity\tools\oss-cad-suite\bin\yosys.exe")
    if os.name == "nt"
    else Path("/mnt/c/Users/PRIYANRAJ J/.gemini/antigravity/tools/oss-cad-suite/bin/yosys.exe")
)


def _run_yosys(script_text: str, cwd: Path) -> str:
    ys_file = ROOT / "tb" / "build" / "yosys_tmp.ys"
    ys_file.parent.mkdir(parents=True, exist_ok=True)
    ys_file.write_text(script_text, encoding="utf-8")
    native_ys = shutil.which("yosys")
    exe = str(YOSYS_EXE) if (os.name == "nt" and YOSYS_EXE.exists()) else (native_ys if native_ys else (str(YOSYS_EXE) if YOSYS_EXE.exists() else "yosys"))
    env = os.environ.copy()
    if YOSYS_EXE.exists():
        oss_root = YOSYS_EXE.parent.parent
        sep = ";" if os.name == "nt" else ":"
        env["YOSYSHQ_ROOT"] = f"{oss_root}{os.sep}"
        env["PATH"] = f"{oss_root / 'bin'}{sep}{oss_root / 'lib'}{sep}" + env.get("PATH", "")
        if os.name != "nt":
            env["WSLENV"] = (env.get("WSLENV", "") + ":PATH/l").lstrip(":")
    proc = subprocess.run(
        [exe, "-s", str(ys_file)],
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    out = proc.stdout + "\n" + proc.stderr
    if proc.returncode != 0:
        raise RuntimeError(f"Yosys failed (exit {proc.returncode}):\n{out}")
    return out


def _parse_stat(yosys_out: str) -> dict[str, int]:
    # Parse final stat cell breakdown block (under "=== design hierarchy ===" or module stats)
    stats: dict[str, int] = {"LUT": 0, "FF": 0, "BRAM36": 0, "BRAM18": 0, "DSP48E1": 0, "LATCH": 0}
    m_all = list(re.finditer(r"^\s+\d+\s+cells\s*\n((?:\s+\d+\s+\S+\s*\n)+)", yosys_out, re.MULTILINE))
    if not m_all:
        return stats
    block = m_all[-1].group(1)
    for line in block.strip().splitlines():
        parts = line.split()
        if len(parts) != 2:
            continue
        cnt_s, cell = int(parts[0]), parts[1]
        if cell.startswith("LUT") or cell == "INV":
            stats["LUT"] += cnt_s
        elif cell.startswith("FD"):
            stats["FF"] += cnt_s
        elif cell == "RAMB36E1":
            stats["BRAM36"] += cnt_s
        elif cell == "RAMB18E1":
            stats["BRAM18"] += cnt_s
        elif cell == "DSP48E1":
            stats["DSP48E1"] += cnt_s
        elif cell.startswith("LD"):
            stats["LATCH"] += cnt_s
    return stats


def main() -> int:
    print("=== Yosys synth_xilinx Structural & DSP=0 Check ===")

    top_ys = """
read_verilog -defer ../../rtl/bit_serial_serializer_bram.v ../../rtl/bit_serial_pe_array.v ../../rtl/precision_ctrl_fsm.v ../../rtl/post_proc_argmax.v ../../rtl/axi_demo_if.v ../../rtl/ps4_bitserial_top.v
synth_xilinx -family xc7 -top ps4_bitserial_top
stat
"""
    top_out = _run_yosys(top_ys, ROOT / "golden" / "vectors")
    top_stats = _parse_stat(top_out)
    print(f"[ps4_bitserial_top] {top_stats}")

    if top_stats["DSP48E1"] != 0:
        raise AssertionError(f"HARD RULE VIOLATION: Yosys inferred {top_stats['DSP48E1']} DSP48E1!")
    if top_stats["LATCH"] != 0:
        raise AssertionError(f"HARD RULE VIOLATION: Yosys inferred {top_stats['LATCH']} latches!")

    # PE array only vs MAC baseline (both LUT-MAC and DSP-MAC)
    pe_ys = """
read_verilog ../../rtl/bit_serial_pe_array.v
synth_xilinx -family xc7 -top bit_serial_pe_array
stat
"""
    pe_stats = _parse_stat(_run_yosys(pe_ys, ROOT / "golden" / "vectors"))

    mac_lut_ys = """
read_verilog ../../rtl/mac_baseline_ref.v
chparam -set FORCE_LUT 1 mac_baseline_ref
synth_xilinx -family xc7 -nodsp -top mac_baseline_ref
stat
"""
    mac_lut_stats = _parse_stat(_run_yosys(mac_lut_ys, ROOT / "golden" / "vectors"))

    mac_dsp_ys = """
read_verilog ../../rtl/mac_baseline_ref.v
chparam -set FORCE_LUT 0 mac_baseline_ref
synth_xilinx -family xc7 -top mac_baseline_ref
stat
"""
    mac_dsp_stats = _parse_stat(_run_yosys(mac_dsp_ys, ROOT / "golden" / "vectors"))

    print(f"[bit_serial_pe_array (16 PEs)] {pe_stats}")
    print(f"[mac_baseline_ref FORCE_LUT=1] {mac_lut_stats}")
    print(f"[mac_baseline_ref FORCE_LUT=0] {mac_dsp_stats}")

    summary = {
        "ps4_bitserial_top": top_stats,
        "bit_serial_pe_array": pe_stats,
        "mac_baseline_lut": mac_lut_stats,
        "mac_baseline_dsp": mac_dsp_stats,
    }
    reports_dir = ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "yosys_synth_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    (reports_dir / "yosys_top_synth.log").write_text(top_out, encoding="utf-8")
    print("[PASS] Yosys synth_xilinx confirmed 0 DSP48E1 and 0 latches!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
