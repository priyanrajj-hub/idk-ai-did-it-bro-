"""
Generate Vitis 2026.1 bare-metal ARM Cortex-A9 platform + application ELF + SD-card BOOT.BIN
from Vivado XSA (reports/ps4_system_wrapper.xsa) and bitstream (reports/ps4_system_wrapper.bit).
Works seamlessly from both Windows Python and WSL Linux.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XSA_PATH = ROOT / "reports" / "ps4_system_wrapper.xsa"
BIT_PATH = ROOT / "reports" / "ps4_system_wrapper.bit"
SW_BUILD_DIR = ROOT / "sw" / "build"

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
app.import_files(from_loc=sw_dir, files=["main.c", "model_data.h"], dest_dir_in_cmp="src")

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


def main() -> int:
    if not XSA_PATH.exists():
        print(f"ERROR: XSA not found at {XSA_PATH}. Run `make vivado` first.", file=sys.stderr)
        return 1
    if not VITIS_BAT.exists():
        print(f"ERROR: Vitis 2026.1 not found at {VITIS_BAT}.", file=sys.stderr)
        return 1

    SW_BUILD_DIR.mkdir(parents=True, exist_ok=True)
    drive_root = Path("C:/") if os.name == "nt" else Path("/mnt/c")
    for stale in drive_root.glob("ps4_vitis_ws*"):
        shutil.rmtree(stale, ignore_errors=True)
    for stale in drive_root.glob("ps4_vitis_stage*"):
        shutil.rmtree(stale, ignore_errors=True)

    run_tag = f"{os.getpid()}_{int(time.time())}"
    win_ws = drive_root / f"ps4_vitis_ws_{run_tag}"
    win_stage = drive_root / f"ps4_vitis_stage_{run_tag}"
    win_stage_cmd = rf"C:\ps4_vitis_stage_{run_tag}"
    win_ws_cmd = rf"C:\ps4_vitis_ws_{run_tag}"

    (win_stage / "src").mkdir(parents=True, exist_ok=True)

    stage_xsa = win_stage / "ps4_system_wrapper.xsa"
    shutil.copy2(XSA_PATH, stage_xsa)
    shutil.copy2(ROOT / "sw" / "main.c", win_stage / "src" / "main.c")
    shutil.copy2(ROOT / "sw" / "model_data.h", win_stage / "src" / "model_data.h")

    stage_out_elf = win_stage / "ps4_demo_app.elf"
    stage_out_fsbl = win_stage / "fsbl.elf"
    stage_out_xparam = win_stage / "xparameters.h"
    vitis_py = win_stage / "vitis_build.py"

    vitis_py.write_text(
        VITIS_SCRIPT_TEMPLATE.format(
            ws_dir=win_ws_cmd,
            xsa_path=rf"{win_stage_cmd}\ps4_system_wrapper.xsa",
            sw_dir=rf"{win_stage_cmd}\src",
            elf_out=rf"{win_stage_cmd}\ps4_demo_app.elf",
            fsbl_out=rf"{win_stage_cmd}\fsbl.elf",
            xparam_out=rf"{win_stage_cmd}\xparameters.h",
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
                ["cmd.exe", "/c", rf"E:\2026.1\Vitis\bin\vitis.bat -s {win_stage_cmd}\vitis_build.py"],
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
            shutil.copy2(BIT_PATH, win_stage / "ps4_system_wrapper.bit")
            bif = win_stage / "ps4_boot.bif"
            bif.write_text(
                "the_ROM_image:\n{\n  [bootloader]fsbl.elf\n  ps4_system_wrapper.bit\n  ps4_demo_app.elf\n}\n",
                encoding="utf-8",
            )
            if os.name == "nt":
                b_proc = subprocess.run(
                    [str(BOOTGEN_EXE), "-arch", "zynq", "-image", "ps4_boot.bif", "-w", "-o", "BOOT.BIN"],
                    cwd=str(win_stage),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    check=False,
                )
            else:
                b_proc = subprocess.run(
                    ["cmd.exe", "/c", rf"cd /d {win_stage_cmd} && E:\2026.1\Vitis\bin\bootgen.bat -arch zynq -image ps4_boot.bif -w -o BOOT.BIN"],
                    cwd="/mnt/c",
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    check=False,
                )
            if b_proc.returncode == 0 and (win_stage / "BOOT.BIN").exists():
                shutil.copy2(win_stage / "BOOT.BIN", SW_BUILD_DIR / "BOOT.BIN")
                shutil.copy2(bif, SW_BUILD_DIR / "ps4_boot.bif")
                print(f"[sw] SD-card BOOT.BIN built: {SW_BUILD_DIR / 'BOOT.BIN'} ({(SW_BUILD_DIR / 'BOOT.BIN').stat().st_size} bytes)")
            else:
                print(f"[sw] Warning: bootgen failed:\n{b_proc.stdout}\n{b_proc.stderr}")
        return 0
    finally:
        shutil.rmtree(win_ws, ignore_errors=True)
        shutil.rmtree(win_stage, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
