"""
Yosys synth_xilinx verification check for ps4_bitserial_top and mac_baseline_ref.
Verifies:
  1. Zero DSP48E1 slices in ps4_bitserial_top
  2. Zero inferred latches (no LDCE/LDPE cells)
  3. Compares LUT/FF/BRAM/DSP area against conventional MAC baseline (LUT-MAC & DSP-MAC)
  4. Writes tool_version dynamically and runs inside a temporary directory so abc.history
     is never left inside golden/vectors/.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
RTL_DIR = ROOT / "rtl"
VEC_DIR = ROOT / "golden" / "vectors"


def _find_yosys() -> str:
    env_exe = os.environ.get("YOSYS_EXE") or os.environ.get("YOSYS_BIN")
    if env_exe and Path(env_exe).is_file():
        return env_exe
    native = shutil.which("yosys")
    if native:
        return native
    win_oss = Path.home() / ".gemini" / "antigravity" / "tools" / "oss-cad-suite" / "bin" / "yosys.exe"
    if win_oss.is_file():
        return str(win_oss)
    raise FileNotFoundError(
        "Yosys executable not found on PATH. Install yosys or set YOSYS_EXE to its full path."
    )


def _yosys_env(exe: str) -> dict[str, str]:
    env = os.environ.copy()
    exe_path = Path(exe).resolve()
    oss_root = exe_path.parent.parent
    if (oss_root / "share" / "yosys").is_dir():
        env.setdefault("YOSYSHQ_ROOT", f"{oss_root}{os.sep}")
    extra_dirs = [str(d) for d in (oss_root / "lib", oss_root / "bin") if d.is_dir()]
    if extra_dirs:
        env["PATH"] = os.pathsep.join(extra_dirs + [env.get("PATH", "")])
    return env


def _get_yosys_version(exe: str) -> tuple[str, str]:
    proc = subprocess.run([exe, "-V"], env=_yosys_env(exe), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
    full = (proc.stdout.strip().splitlines() or ["unknown"])[0]
    m = re.match(r"^(Yosys\s+[^\s(]+)", full)
    short = m.group(1) if m else full
    return short, full


def _run_yosys(exe: str, script_text: str, work_dir: Path) -> str:
    ys_file = work_dir / "yosys_tmp.ys"
    ys_file.write_text(script_text, encoding="utf-8")
    proc = subprocess.run(
        [exe, "-s", str(ys_file)],
        cwd=str(work_dir),
        env=_yosys_env(exe),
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


def _rtl_paths(*names: str) -> str:
    return " ".join(f'"{(RTL_DIR / n).as_posix()}"' for n in names)


def main() -> int:
    exe = _find_yosys()
    short_ver, full_ver = _get_yosys_version(exe)
    print(f"=== Yosys synth_xilinx Structural & DSP=0 Check ({short_ver}) ===")

    with tempfile.TemporaryDirectory(prefix="ps4_yosys_") as tmp_s:
        work_dir = Path(tmp_s)
        # Copy .mem init files into isolated temp dir so $readmemh resolves cleanly
        # and abc.history / scratch artifacts never pollute golden/vectors/.
        for mem_f in VEC_DIR.glob("*.mem"):
            shutil.copy2(mem_f, work_dir / mem_f.name)

        top_ys = f"""
read_verilog -defer {_rtl_paths(
    "bit_serial_serializer_bram.v",
    "bit_serial_pe_array.v",
    "precision_ctrl_fsm.v",
    "post_proc_argmax.v",
    "axi_demo_if.v",
    "ps4_bitserial_top.v",
)}
synth_xilinx -family xc7 -top ps4_bitserial_top
stat
"""
        top_out = _run_yosys(exe, top_ys, work_dir)
        top_stats = _parse_stat(top_out)
        print(f"[ps4_bitserial_top] {top_stats}")

        if top_stats["DSP48E1"] != 0:
            raise AssertionError(f"HARD RULE VIOLATION: Yosys inferred {top_stats['DSP48E1']} DSP48E1!")
        if top_stats["LATCH"] != 0:
            raise AssertionError(f"HARD RULE VIOLATION: Yosys inferred {top_stats['LATCH']} latches!")

        pe_ys = f"""
read_verilog {_rtl_paths("bit_serial_pe_array.v")}
synth_xilinx -family xc7 -top bit_serial_pe_array
stat
"""
        pe_stats = _parse_stat(_run_yosys(exe, pe_ys, work_dir))

        mac_lut_ys = f"""
read_verilog {_rtl_paths("mac_baseline_ref.v")}
chparam -set FORCE_LUT 1 mac_baseline_ref
synth_xilinx -family xc7 -nodsp -top mac_baseline_ref
stat
"""
        mac_lut_stats = _parse_stat(_run_yosys(exe, mac_lut_ys, work_dir))

        mac_dsp_ys = f"""
read_verilog {_rtl_paths("mac_baseline_ref.v")}
chparam -set FORCE_LUT 0 mac_baseline_ref
synth_xilinx -family xc7 -top mac_baseline_ref
stat
"""
        mac_dsp_stats = _parse_stat(_run_yosys(exe, mac_dsp_ys, work_dir))

    # Defensive cleanup in case an older run left abc.history behind
    stale_abc = VEC_DIR / "abc.history"
    if stale_abc.exists():
        stale_abc.unlink()

    print(f"[bit_serial_pe_array (16 PEs)] {pe_stats}")
    print(f"[mac_baseline_ref FORCE_LUT=1] {mac_lut_stats}")
    print(f"[mac_baseline_ref FORCE_LUT=0] {mac_dsp_stats}")

    summary = {
        "tool_version": short_ver,
        "tool_version_full": full_ver,
        "ps4_bitserial_top": top_stats,
        "bit_serial_pe_array": pe_stats,
        "mac_baseline_lut": mac_lut_stats,
        "mac_baseline_dsp": mac_dsp_stats,
    }
    reports_dir = ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "yosys_synth_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    (reports_dir / "yosys_top_synth.log").write_text(top_out, encoding="utf-8")
    print(f"[PASS] {short_ver} synth_xilinx confirmed 0 DSP48E1 and 0 latches!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
