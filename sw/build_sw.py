"""
What is this file?
Automated Vitis 2026.1 bare-metal build script for the ARM Cortex-A9 Processing System (PS).
It stages every C source (*.c) and header (*.h) file under sw/, creates the Zynq platform
from Vivado's exported Xilinx Support Archive (XSA: reports/ps4_system_wrapper.xsa),
compiles all C modules at -O2 optimization, and packages the First Stage Boot Loader (FSBL),
Programmable Logic (PL) bitstream, and Executable and Linkable Format (ELF) application into
sw/build/BOOT.BIN alongside sw/build/xparameters.h, fsbl.elf, and ps4_demo_app.elf.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SW_DIR = ROOT / "sw"
XSA_PATH = ROOT / "reports" / "ps4_system_wrapper.xsa"
BIT_PATH = ROOT / "reports" / "ps4_system_wrapper.bit"
SW_BUILD_DIR = SW_DIR / "build"

if os.name == "nt":
    VITIS_BAT = Path(r"E:\2026.1\Vitis\bin\vitis.bat")
    BOOTGEN_EXE = Path(r"E:\2026.1\Vitis\bin\bootgen.bat")
    WIN_STAGE = Path(r"C:\ps4_vitis_stage")
    WIN_WS = Path(r"C:\ps4_vitis_ws")
else:
    VITIS_BAT = Path("/mnt/e/2026.1/Vitis/bin/vitis.bat")
    BOOTGEN_EXE = Path("/mnt/e/2026.1/Vitis/bin/bootgen.bat")
    WIN_STAGE = Path("/mnt/c/ps4_vitis_stage")
    WIN_WS = Path("/mnt/c/ps4_vitis_ws")


VITIS_SCRIPT_TEMPLATE = r'''
import os
import shutil
from pathlib import Path
import vitis

ws = r"{ws_dir}"
xsa = r"{xsa_path}"
sw_dir = r"{sw_dir}"
sw_files = {sw_files_repr}

client = vitis.create_client()
client.set_workspace(path=ws)

platform = client.create_platform_component(
    name="ps4_zed_plat",
    hw_design=xsa,
    os="standalone",
    cpu="ps7_cortexa9_0",
    domain_name="standalone_ps7_cortexa9_0",
)
platform = client.get_component(name="ps4_zed_plat")
platform.build()

xpfm = os.path.join(ws, "ps4_zed_plat", "export", "ps4_zed_plat", "ps4_zed_plat.xpfm")
app = client.create_app_component(
    name="ps4_demo_app",
    platform=xpfm,
    domain="standalone_ps7_cortexa9_0",
    template="empty_application",
)
app = client.get_component(name="ps4_demo_app")
app.import_files(from_loc=sw_dir, files=sw_files, dest_dir_in_cmp="src")

# Enable -O2 optimization for honest ARM Cortex-A9 C baseline benchmarking
try:
    app.set_app_config(key="USER_COMPILE_OPTIMIZATION_LEVEL", values="-O2")
    print("VITIS_OPT_LEVEL=-O2")
except Exception as exc:
    print("VITIS_OPT_WARN:", exc)
    try:
        app.set_app_config(key="USER_COMPILE_OTHER_FLAGS", values="-O2")
    except Exception:
        pass

app.build()

xparam_candidates = list(Path(ws, "ps4_zed_plat").rglob("xparameters.h"))
if xparam_candidates:
    shutil.copy2(xparam_candidates[0], r"{xparam_out}")

fsbl_candidates = list(Path(ws, "ps4_zed_plat").rglob("fsbl.elf"))
if fsbl_candidates:
    shutil.copy2(fsbl_candidates[0], r"{fsbl_out}")

elf_src = os.path.join(ws, "ps4_demo_app", "build", "ps4_demo_app.elf")
if not os.path.exists(elf_src):
    raise RuntimeError(f"ELF not produced at {{elf_src}}")
shutil.copy2(elf_src, r"{elf_out}")
print("VITIS_BUILD_OK:", r"{elf_out}")
vitis.dispose()
'''


def _short_path(p: Path) -> str:
    if os.name != "nt":
        return str(p)
    import ctypes
    buf = ctypes.create_unicode_buffer(512)
    res = ctypes.windll.kernel32.GetShortPathNameW(str(p), buf, 512)
    return buf.value if res else str(p)


def collect_sw_sources(sw_dir: Path) -> list[Path]:
    c_files = sorted(sw_dir.glob("*.c"))
    h_files = sorted(sw_dir.glob("*.h"))
    if not c_files:
        raise RuntimeError(f"No .c files found in {sw_dir}")
    return [*c_files, *h_files]


def main() -> int:
    if not XSA_PATH.exists():
        print(f"ERROR: XSA not found at {XSA_PATH}. Run `make vivado` first.", file=sys.stderr)
        return 1
    if not VITIS_BAT.exists():
        print(f"ERROR: Vitis 2026.1 not found at {VITIS_BAT}.", file=sys.stderr)
        return 1

    sw_sources = collect_sw_sources(SW_DIR)
    sw_names = [p.name for p in sw_sources]
    print(f"[sw] Staging {len(sw_names)} files: {', '.join(sw_names)}")

    SW_BUILD_DIR.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(WIN_WS, ignore_errors=True)
    shutil.rmtree(WIN_STAGE, ignore_errors=True)
    (WIN_STAGE / "src").mkdir(parents=True, exist_ok=True)

    stage_xsa = WIN_STAGE / "ps4_system_wrapper.xsa"
    shutil.copy2(XSA_PATH, stage_xsa)
    for src_file in sw_sources:
        shutil.copy2(src_file, WIN_STAGE / "src" / src_file.name)

    stage_out_elf = WIN_STAGE / "ps4_demo_app.elf"
    stage_out_fsbl = WIN_STAGE / "fsbl.elf"
    stage_out_xparam = WIN_STAGE / "xparameters.h"
    vitis_py = WIN_STAGE / "vitis_build.py"

    vitis_py.write_text(
        VITIS_SCRIPT_TEMPLATE.format(
            ws_dir=r"C:\ps4_vitis_ws",
            xsa_path=r"C:\ps4_vitis_stage\ps4_system_wrapper.xsa",
            sw_dir=r"C:\ps4_vitis_stage\src",
            sw_files_repr=repr(sw_names),
            elf_out=r"C:\ps4_vitis_stage\ps4_demo_app.elf",
            fsbl_out=r"C:\ps4_vitis_stage\fsbl.elf",
            xparam_out=r"C:\ps4_vitis_stage\xparameters.h",
        ),
        encoding="utf-8",
    )

    try:
        print(f"[sw] Running Vitis 2026.1 headless build from {XSA_PATH.name} ...")
        if os.name == "nt":
            proc = subprocess.run(
                [str(VITIS_BAT), "-s", _short_path(vitis_py)],
                cwd=str(ROOT),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        else:
            proc = subprocess.run(
                ["cmd.exe", "/c", r"E:\2026.1\Vitis\bin\vitis.bat -s C:\ps4_vitis_stage\vitis_build.py"],
                cwd="/mnt/c",
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        (ROOT / "reports" / "vitis_sw_build.log").write_text(
            proc.stdout + "\n" + proc.stderr, encoding="utf-8"
        )
        if proc.returncode != 0 or not stage_out_elf.exists():
            print(proc.stdout[-2500:])
            print(proc.stderr[-2500:], file=sys.stderr)
            return proc.returncode or 1

        elf_out = SW_BUILD_DIR / "ps4_demo_app.elf"
        xparam_out = SW_BUILD_DIR / "xparameters.h"
        fsbl_out = SW_BUILD_DIR / "fsbl.elf"
        shutil.copy2(stage_out_elf, elf_out)
        if stage_out_xparam.exists():
            shutil.copy2(stage_out_xparam, xparam_out)
        if stage_out_fsbl.exists():
            shutil.copy2(stage_out_fsbl, fsbl_out)
        shutil.copy2(vitis_py, SW_BUILD_DIR / "vitis_build.py")

        print(f"[sw] Bare-metal ARM ELF built: {elf_out} ({elf_out.stat().st_size} bytes)")

        # Generate SD-card BOOT.BIN using bootgen if FSBL & bitstream are available
        if fsbl_out.exists() and BIT_PATH.exists() and BOOTGEN_EXE.exists():
            shutil.copy2(BIT_PATH, WIN_STAGE / "ps4_system_wrapper.bit")
            bif = WIN_STAGE / "ps4_boot.bif"
            bif.write_text(
                "the_ROM_image:\n{\n  [bootloader]fsbl.elf\n  ps4_system_wrapper.bit\n  ps4_demo_app.elf\n}\n",
                encoding="utf-8",
            )
            if os.name == "nt":
                b_proc = subprocess.run(
                    [str(BOOTGEN_EXE), "-arch", "zynq", "-image", "ps4_boot.bif", "-w", "-o", "BOOT.BIN"],
                    cwd=str(WIN_STAGE),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    check=False,
                )
            else:
                b_proc = subprocess.run(
                    ["cmd.exe", "/c", r"cd /d C:\ps4_vitis_stage && E:\2026.1\Vitis\bin\bootgen.bat -arch zynq -image ps4_boot.bif -w -o BOOT.BIN"],
                    cwd="/mnt/c",
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    check=False,
                )
            if b_proc.returncode == 0 and (WIN_STAGE / "BOOT.BIN").exists():
                shutil.copy2(WIN_STAGE / "BOOT.BIN", SW_BUILD_DIR / "BOOT.BIN")
                shutil.copy2(bif, SW_BUILD_DIR / "ps4_boot.bif")
                print(f"[sw] SD-card BOOT.BIN built: {SW_BUILD_DIR / 'BOOT.BIN'} ({(SW_BUILD_DIR / 'BOOT.BIN').stat().st_size} bytes)")
            else:
                print(f"[sw] Warning: bootgen failed:\n{b_proc.stdout}\n{b_proc.stderr}")
                return 1
        return 0
    finally:
        shutil.rmtree(WIN_WS, ignore_errors=True)
        shutil.rmtree(WIN_STAGE, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
