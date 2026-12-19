"""
Generate a ready-to-open Vivado xsim Waveform Database (.wdb) logging all internal
PL module signals across 1 complete 8-bit inference + 1 complete 4-bit inference.
Also copies Review 1 PPT artifacts into the dedicated `REVIEW 1 PPT/` download folder.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
VIVADO_BIN = Path(r"E:\2026.1\Vivado\bin")
WAVE_DIR = ROOT / "docs" / "waveforms"

RTL_ALL = [
    "rtl/bit_serial_serializer_bram.v",
    "rtl/bit_serial_pe_array.v",
    "rtl/precision_ctrl_fsm.v",
    "rtl/post_proc_argmax.v",
    "rtl/axi_demo_if.v",
    "rtl/ps4_bitserial_top.v",
]


def _run(cmd: list[str], cwd: Path) -> str:
    p = subprocess.run(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=90, check=False)
    out = p.stdout + "\n" + p.stderr
    if p.returncode != 0:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(cmd)}\n{out}")
    return out


def main() -> int:
    WAVE_DIR.mkdir(parents=True, exist_ok=True)
    wdb_out = WAVE_DIR / "ps4_vivado_demo.wdb"
    tcl_batch = WAVE_DIR / "_xsim_log_wave.tcl"
    tcl_batch.write_text(
        "log_wave -recursive /tb_ps4_system/dut\nrun all\nquit\n",
        encoding="utf-8",
    )

    print("[xsim-wdb] Compiling RTL + tb_ps4_system ...", flush=True)
    _run([str(VIVADO_BIN / "xvlog.bat"), "-sv"] + [f for f in RTL_ALL + ["tb/tb_ps4_system.v"]], ROOT)
    print("[xsim-wdb] Elaborating with -debug typical ...", flush=True)
    _run([str(VIVADO_BIN / "xelab.bat"), "tb_ps4_system", "-debug", "typical", "-s", "ps4_gui_sim", "--timescale", "1ns/1ps"], ROOT)
    print("[xsim-wdb] Running xsim (N=20 8b + 4b) and saving WDB ...", flush=True)
    sim_out = _run(
        [
            str(VIVADO_BIN / "xsim.bat"),
            "ps4_gui_sim",
            "-wdb",
            "docs/waveforms/ps4_vivado_demo.wdb",
            "-tclbatch",
            "docs/waveforms/_xsim_log_wave.tcl",
        ],
        ROOT,
    )
    print(sim_out.strip().splitlines()[-4:])
    if "PASS:" not in sim_out:
        raise AssertionError(f"Expected PASS in xsim WDB run, got:\n{sim_out}")
    tcl_batch.unlink(missing_ok=True)
    shutil.rmtree(ROOT / "xsim.dir", ignore_errors=True)
    for junk in ("xelab.pb", "xvlog.pb"):
        (ROOT / junk).unlink(missing_ok=True)

    # Populate top-level REVIEW 1 PPT download folder
    dl_dir = ROOT / "REVIEW 1 PPT"
    dl_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "docs" / "review1" / "review1.pptx", dl_dir / "Review1_PS4_BitSerial.pptx")
    shutil.copy2(ROOT / "docs" / "review1" / "review1_summary.md", dl_dir / "Review1_Checklist_Summary.md")
    shutil.copy2(ROOT / "docs" / "review1" / "pitch_and_qa.md", dl_dir / "Review1_Pitch_and_QA.md")
    print(f"WDB written: {wdb_out} ({wdb_out.stat().st_size} bytes)")
    print(f"REVIEW 1 PPT download folder ready: {dl_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
