"""
Generate Vitis 2026.1 bare-metal ARM Cortex-A9 platform + application ELF from Vivado XSA.
Supports Vitis 2026.1 Unified Python CLI (`vitis -s`).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VITIS_BAT = Path(r"E:\2026.1\Vitis\bin\vitis.bat")
XSA_PATH = ROOT / "reports" / "ps4_system_wrapper.xsa"
SW_BUILD_DIR = ROOT / "sw" / "build"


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
app.build()

# Also copy generated xparameters.h for auditability
xparam_candidates = list(Path(ws, "ps4_zed_plat").rglob("xparameters.h"))
if xparam_candidates:
    shutil.copy2(xparam_candidates[0], r"{xparam_out}")

elf_src = os.path.join(ws, "ps4_demo_app", "build", "ps4_demo_app.elf")
if not os.path.exists(elf_src):
    raise RuntimeError(f"ELF not produced at {{elf_src}}")
shutil.copy2(elf_src, r"{elf_out}")
print("VITIS_BUILD_OK:", r"{elf_out}")
vitis.dispose()
'''


def _short_path(p: Path) -> str:
    if sys.platform != "win32":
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
    # Use fresh nonexistent space-free temp dirs for Vitis 2026.1 compatibility on Windows
    ws_dir = Path(r"C:\ps4_vitis_ws")
    stage_dir = Path(r"C:\ps4_vitis_stage")
    shutil.rmtree(ws_dir, ignore_errors=True)
    shutil.rmtree(stage_dir, ignore_errors=True)
    (stage_dir / "src").mkdir(parents=True, exist_ok=True)

    stage_xsa = stage_dir / "ps4_system_wrapper.xsa"
    shutil.copy2(XSA_PATH, stage_xsa)
    shutil.copy2(ROOT / "sw" / "main.c", stage_dir / "src" / "main.c")
    shutil.copy2(ROOT / "sw" / "model_data.h", stage_dir / "src" / "model_data.h")

    vitis_py = SW_BUILD_DIR / "vitis_build.py"
    elf_out = SW_BUILD_DIR / "ps4_demo_app.elf"
    xparam_out = SW_BUILD_DIR / "xparameters.h"
    vitis_py.write_text(
        VITIS_SCRIPT_TEMPLATE.format(
            ws_dir=str(ws_dir),
            xsa_path=str(stage_xsa),
            sw_dir=str(stage_dir / "src"),
            elf_out=str(elf_out),
            xparam_out=str(xparam_out),
        ),
        encoding="utf-8",
    )

    try:
        print(f"[sw] Running Vitis 2026.1 headless build from {XSA_PATH.name} ...")
        proc = subprocess.run(
            [str(VITIS_BAT), "-s", _short_path(vitis_py)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        (ROOT / "reports" / "vitis_sw_build.log").write_text(
            proc.stdout + "\n" + proc.stderr, encoding="utf-8"
        )
        if proc.returncode != 0 or not elf_out.exists():
            print(proc.stdout[-2000:])
            print(proc.stderr[-2000:], file=sys.stderr)
            return proc.returncode or 1
        print(f"[sw] Bare-metal ARM ELF built: {elf_out} ({elf_out.stat().st_size} bytes)")
        return 0
    finally:
        shutil.rmtree(ws_dir, ignore_errors=True)
        shutil.rmtree(stage_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
