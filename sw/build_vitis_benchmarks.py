"""
Build standalone Vitis 2026.1 bare-metal benchmark ELFs (`ps_only_bench.elf`,
`pl_only_bench.elf`, and `ps4_demo_app.elf`) from `reports/ps4_system_wrapper.xsa`
and leave a clean openable Vitis Unified IDE 2026.1 workspace at `C:\\ps4_vitis_bench_ws`.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
XSA_PATH = ROOT / "reports" / "ps4_system_wrapper.xsa"
REL_XSA = ROOT / "release" / "ps4_system_wrapper.xsa"
SW_BUILD_DIR = ROOT / "sw" / "build"

if os.name == "nt":
    VITIS_BAT = Path(r"E:\2026.1\Vitis\bin\vitis.bat")
else:
    VITIS_BAT = Path("/mnt/e/2026.1/Vitis/bin/vitis.bat")


VITIS_MULTI_APP_TEMPLATE = r'''
import os
import shutil
import vitis

ws = r"{ws_dir}"
xsa = r"{xsa_path}"
stage_src = r"{stage_src}"
out_dir = r"{out_dir}"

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

apps = [
    ("ps_only_bench", ["ps_only_bench.c", "ps4_c_infer.h", "model_data.h"]),
    ("pl_only_bench", ["pl_only_bench.c", "model_data.h"]),
    ("ps4_demo_app", ["main.c", "model_data.h"]),
]

for app_name, src_files in apps:
    app = client.create_app_component(
        name=app_name,
        platform=xpfm,
        domain="standalone_ps7_cortexa9_0",
        template="empty_application",
    )
    app = client.get_component(name=app_name)
    app.import_files(from_loc=stage_src, files=src_files, dest_dir_in_cmp="src")
    try:
        app.set_app_config(key="USER_COMPILE_OPTIMIZATION_LEVEL", values="-O2")
        print(f"VITIS_OPT_LEVEL[{{app_name}}]=-O2")
    except Exception as exc:
        print(f"VITIS_OPT_WARN[{{app_name}}]:", exc)
    app.build()
    elf_src = os.path.join(ws, app_name, "build", f"{{app_name}}.elf")
    if not os.path.exists(elf_src):
        raise RuntimeError(f"ELF not produced for {{app_name}} at {{elf_src}}")
    elf_dst = os.path.join(out_dir, f"{{app_name}}.elf")
    shutil.copy2(elf_src, elf_dst)
    print(f"VITIS_ELF_OK: {{elf_dst}} ({{os.path.getsize(elf_dst)}} bytes)")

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
    ap = argparse.ArgumentParser(description="Build standalone PS, PL, and combined ELFs in Vitis 2026.1")
    ap.add_argument("--ws", default=r"C:\ps4_vitis_bench_ws", help="Persistent Windows Vitis workspace path")
    args = ap.parse_args()

    xsa = XSA_PATH if XSA_PATH.is_file() else REL_XSA
    if not xsa.is_file():
        print(f"ERROR: XSA not found at {XSA_PATH} or {REL_XSA}", file=sys.stderr)
        return 1
    if not VITIS_BAT.exists():
        print(f"ERROR: Vitis 2026.1 not found at {VITIS_BAT}", file=sys.stderr)
        return 1

    SW_BUILD_DIR.mkdir(parents=True, exist_ok=True)
    ws_win = args.ws
    if os.name == "nt":
        ws_path = Path(ws_win)
        stage_dir = Path(r"C:\ps4_vitis_bench_stage")
    else:
        # Convert C:\... to /mnt/c/... for WSL Python staging
        drive = ws_win[0].lower()
        rest = ws_win[2:].lstrip("\\/").replace("\\", "/")
        ws_path = Path(f"/mnt/{drive}/{rest}")
        stage_dir = Path("/mnt/c/ps4_vitis_bench_stage")

    shutil.rmtree(ws_path, ignore_errors=True)
    shutil.rmtree(stage_dir, ignore_errors=True)
    (stage_dir / "src").mkdir(parents=True, exist_ok=True)
    (stage_dir / "out").mkdir(parents=True, exist_ok=True)

    shutil.copy2(xsa, stage_dir / "ps4_system_wrapper.xsa")
    for fname in ("main.c", "ps_only_bench.c", "pl_only_bench.c", "ps4_c_infer.h", "model_data.h"):
        shutil.copy2(ROOT / "sw" / fname, stage_dir / "src" / fname)

    vitis_py = stage_dir / "build_benchmarks.py"
    vitis_py.write_text(
        VITIS_MULTI_APP_TEMPLATE.format(
            ws_dir=ws_win,
            xsa_path=r"C:\ps4_vitis_bench_stage\ps4_system_wrapper.xsa",
            stage_src=r"C:\ps4_vitis_bench_stage\src",
            out_dir=r"C:\ps4_vitis_bench_stage\out",
        ),
        encoding="utf-8",
    )

    try:
        print(f"[vitis] Building PS-only, PL-only, and combined ELFs at {ws_win} ...")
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
                ["cmd.exe", "/c", r"E:\2026.1\Vitis\bin\vitis.bat -s C:\ps4_vitis_bench_stage\build_benchmarks.py"],
                cwd="/mnt/c",
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        log_path = ROOT / "reports" / "vitis_benchmarks_build.log"
        log_path.write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        if proc.returncode != 0:
            print(proc.stdout[-2500:])
            print(proc.stderr[-2500:], file=sys.stderr)
            return proc.returncode or 1

        for elf_name in ("ps_only_bench.elf", "pl_only_bench.elf", "ps4_demo_app.elf"):
            src = stage_dir / "out" / elf_name
            dst = SW_BUILD_DIR / elf_name
            shutil.copy2(src, dst)
            print(f"[vitis] Built {dst} ({dst.stat().st_size:,} bytes)")
        print(f"[vitis] Workspace ready to open in Vitis 2026.1 IDE: {ws_win}")
        print(f"[vitis] Full build log saved: {log_path}")
        return 0
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
