"""
One-click JTAG deployment helper for Digilent ZedBoard via Xilinx XSDB/XSCT 2026.1.
Programs the PL bitstream (reports/ps4_system_wrapper.bit), runs ps7_init from the XSA,
downloads sw/build/ps4_demo_app.elf to ARM Cortex-A9 core 0, and starts execution.
Also prints SD-card BOOT.BIN instructions when BOOT.BIN is present.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REL = ROOT / "release"
BIT_PATH = (ROOT / "reports" / "ps4_system_wrapper.bit") if (ROOT / "reports" / "ps4_system_wrapper.bit").is_file() else (REL / "ps4_system_wrapper.bit")
XSA_PATH = (ROOT / "reports" / "ps4_system_wrapper.xsa") if (ROOT / "reports" / "ps4_system_wrapper.xsa").is_file() else (REL / "ps4_system_wrapper.xsa")
ELF_PATH = (ROOT / "sw" / "build" / "ps4_demo_app.elf") if (ROOT / "sw" / "build" / "ps4_demo_app.elf").is_file() else (REL / "ps4_demo_app.elf")
BOOT_BIN = (ROOT / "sw" / "build" / "BOOT.BIN") if (ROOT / "sw" / "build" / "BOOT.BIN").is_file() else (REL / "BOOT.BIN")


def _extract_ps7_init(xsa_path: Path, dest_dir: Path) -> Path:
    with zipfile.ZipFile(xsa_path, "r") as zf:
        candidates = [n for n in zf.namelist() if n.endswith("ps7_init.tcl")]
        if not candidates:
            raise RuntimeError(f"ps7_init.tcl not found inside {xsa_path}")
        raw = zf.read(candidates[0])
    out = dest_dir / "ps7_init.tcl"
    out.write_bytes(raw)
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Deploy PS 4 bitstream + ELF to Digilent ZedBoard over JTAG")
    parser.add_argument("--dry-run", action="store_true", help="Generate xsdb script without connecting to JTAG hardware")
    args = parser.parse_args()

    for p in (BIT_PATH, XSA_PATH, ELF_PATH):
        if not p.exists():
            print(f"ERROR: missing required file {p}", file=sys.stderr)
            return 1

    stage = Path(r"C:\ps4_jtag_stage") if os.name == "nt" else Path("/mnt/c/ps4_jtag_stage")
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(BIT_PATH, stage / "ps4_system_wrapper.bit")
        shutil.copy2(ELF_PATH, stage / "ps4_demo_app.elf")
        _extract_ps7_init(XSA_PATH, stage)

        xsdb_tcl = stage / "run_ps4_jtag.tcl"
        xsdb_tcl.write_text(
            "connect\n"
            "after 300\n"
            "targets\n"
            'targets -set -filter {name =~ "*xc7z020*" || name =~ "*ARM*#0*"}\n'
            "rst -system\n"
            "after 200\n"
            "fpga -file C:/ps4_jtag_stage/ps4_system_wrapper.bit\n"
            'targets -set -filter {name =~ "*Cortex-A9*#0*" || name =~ "*ARM*#0*"}\n'
            "source C:/ps4_jtag_stage/ps7_init.tcl\n"
            "ps7_init\n"
            "ps7_post_config\n"
            "dow C:/ps4_jtag_stage/ps4_demo_app.elf\n"
            "con\n"
            'puts "ZEDBOARD_RUNNING: Open Studio Web UI or sw/uart_capture.py at 115200 8N1."\n'
            "exit\n",
            encoding="utf-8",
        )

        print(f"Generated JTAG XSDB script: {xsdb_tcl}")
        if BOOT_BIN.exists():
            print(f"SD Card option: copy {BOOT_BIN} to a FAT32 SD card root, set JP7..JP11 to SD boot, power on.")

        if args.dry_run:
            print("[dry-run] Skipping JTAG execution.")
            return 0

        if os.name == "nt":
            proc = subprocess.run(
                [r"E:\2026.1\Vitis\bin\xsdb.bat", str(xsdb_tcl)],
                stdin=subprocess.DEVNULL,
                text=True,
                check=False,
            )
        else:
            proc = subprocess.run(
                ["cmd.exe", "/c", r"E:\2026.1\Vitis\bin\xsdb.bat C:\ps4_jtag_stage\run_ps4_jtag.tcl"],
                cwd="/mnt/c",
                stdin=subprocess.DEVNULL,
                text=True,
                check=False,
            )
        return proc.returncode
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
