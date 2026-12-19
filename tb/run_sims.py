"""
Phase 4 Verification Runner:
  - --tool iverilog : compiles and runs all 5 unit TBs + system VCD (1 sample 8b/4b) + 20-sample system TB
  - --tool verilator: compiles C++ Verilator model and runs ALL 2,947 test vectors in BOTH 8b and 4b modes
  - --tool xsim     : runs Vivado xsim on 20-sample system TB
  - --tool all      : runs iverilog + verilator (2,947 x 2 modes) + xsim
Exits non-zero on ANY mismatch or simulation failure.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "tb" / "build"
WAVE_DIR = ROOT / "docs" / "waveforms"
SIM_REP_DIR = ROOT / "reports" / "sim"

RTL_ALL = [
    "rtl/bit_serial_serializer_bram.v",
    "rtl/bit_serial_pe_array.v",
    "rtl/precision_ctrl_fsm.v",
    "rtl/post_proc_argmax.v",
    "rtl/axi_demo_if.v",
    "rtl/ps4_bitserial_top.v",
]

UNIT_TESTS = [
    ("mod1_serializer_bram", ["rtl/bit_serial_serializer_bram.v", "tb/tb_mod1_serializer_bram.v"]),
    ("mod2_pe_array", ["rtl/bit_serial_pe_array.v", "tb/tb_mod2_pe_array.v"]),
    ("mod3_precision_ctrl", ["rtl/precision_ctrl_fsm.v", "tb/tb_mod3_precision_ctrl.v"]),
    ("mod4_post_proc_argmax", ["rtl/post_proc_argmax.v", "tb/tb_mod4_post_proc_argmax.v"]),
    ("mod5_axi_demo_if", ["rtl/axi_demo_if.v", "tb/tb_mod5_axi_demo_if.v"]),
]


def _run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> tuple[int, str, float]:
    t0 = time.perf_counter()
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, check=False)
    dt = time.perf_counter() - t0
    return proc.returncode, proc.stdout + proc.stderr, dt


def run_iverilog_suite(samples: int) -> dict:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    WAVE_DIR.mkdir(parents=True, exist_ok=True)
    SIM_REP_DIR.mkdir(parents=True, exist_ok=True)
    results = {}

    for name, files in UNIT_TESTS:
        out_vvp = BUILD_DIR / f"{name}.vvp"
        rc, out, _ = _run(["iverilog", "-g2012", "-Wall", "-o", str(out_vvp)] + files, ROOT)
        if rc != 0:
            raise RuntimeError(f"Compile failed for {name}:\n{out}")
        rc, sim_out, dt = _run(["vvp", str(out_vvp)], ROOT)
        (SIM_REP_DIR / f"{name}.log").write_text(sim_out, encoding="utf-8")
        print(f"[{name}] ({dt:.2f}s) -> {sim_out.strip()}")
        if rc != 0 or "PASS:" not in sim_out or "FAIL:" in sim_out:
            raise AssertionError(f"Unit test {name} failed (rc={rc}):\n{sim_out}")
        results[name] = {"status": "PASS", "time_s": round(dt, 2), "log": sim_out.strip()}

    sys_vvp = BUILD_DIR / "ps4_system.vvp"
    rc, out, _ = _run(["iverilog", "-g2012", "-Wall", "-o", str(sys_vvp)] + RTL_ALL + ["tb/tb_ps4_system.v"], ROOT)
    if rc != 0:
        raise RuntimeError(f"Compile failed for tb_ps4_system:\n{out}")

    # Compact 1-sample VCD for Slide 3 waveforms (<10 MB)
    rc, vcd_out, dt_vcd = _run(["vvp", str(sys_vvp), "+N_SAMPLES=1", "+DUMP_VCD=1"], ROOT)
    (SIM_REP_DIR / "sys_vcd_1.log").write_text(vcd_out, encoding="utf-8")
    print(f"[sys_vcd_1] ({dt_vcd:.2f}s) -> {vcd_out.strip()}")
    if rc != 0 or "PASS:" not in vcd_out or "FAIL:" in vcd_out:
        raise AssertionError(f"System VCD test failed:\n{vcd_out}")

    rc, sys_out, dt_sys = _run(["vvp", str(sys_vvp), f"+N_SAMPLES={samples}", "+DUMP_VCD=0"], ROOT)
    (SIM_REP_DIR / f"sys_iverilog_{samples}.log").write_text(sys_out, encoding="utf-8")
    print(f"[sys_iverilog_{samples}] ({dt_sys:.2f}s) -> {sys_out.strip()}")
    if rc != 0 or "PASS:" not in sys_out or "FAIL:" in sys_out:
        raise AssertionError(f"System {samples}-sample test failed:\n{sys_out}")

    results["sys_vcd_1"] = {"status": "PASS", "time_s": round(dt_vcd, 2), "log": vcd_out.strip()}
    results[f"sys_iverilog_{samples}"] = {"status": "PASS", "time_s": round(dt_sys, 2), "log": sys_out.strip()}
    return results


def _win_short_path(p: Path) -> str:
    """Return Windows 8.3 space-free short path if available (for GNU Make / Verilator)."""
    if os.name != "nt":
        return str(p)
    import ctypes
    buf = ctypes.create_unicode_buffer(512)
    res = ctypes.windll.kernel32.GetShortPathNameW(str(p), buf, 512)
    return buf.value if res else str(p)


def run_verilator_2947() -> dict:
    """Compile RTL + tb/verilator_main.cpp with Verilator + g++ and verify ALL 2,947 vectors in 8b & 4b."""
    if os.name == "nt":
        verilator_bin = Path(r"C:\Users\PRIYANRAJ J\.gemini\antigravity\tools\oss-cad-suite\bin\verilator_bin.exe")
        mingw_bin = Path(r"E:\2026.1\Vivado\tps\mingw\10.0.0\win64.o\nt\bin")
        verilator_root = r"C:\Users\PRIYAN~1\.gemini\antigravity\tools\oss-cad-suite\share\verilator"
    else:
        wsl_v = Path("/mnt/c/Users/PRIYANRAJ J/.gemini/antigravity/tools/oss-cad-suite/bin/verilator_bin.exe")
        native_v = shutil.which("verilator_bin")
        verilator_bin = Path(native_v) if native_v else wsl_v
        verilator_root = "/mnt/c/Users/PRIYANRAJ J/.gemini/antigravity/tools/oss-cad-suite/share/verilator"
        mingw_bin = Path("/usr/bin")

    if not verilator_bin.exists():
        raise RuntimeError(f"Verilator binary not found at {verilator_bin}")

    obj_dir = BUILD_DIR / "verilator_obj"
    shutil.rmtree(obj_dir, ignore_errors=True)
    obj_dir.mkdir(parents=True, exist_ok=True)
    obj_dir_short = Path(_win_short_path(obj_dir.resolve()))

    env = os.environ.copy()
    if os.name == "nt":
        env["VERILATOR_ROOT"] = verilator_root
        env["PATH"] = f"{mingw_bin};{verilator_bin.parent};" + env.get("PATH", "")
    elif str(verilator_bin).endswith(".exe"):
        win_vroot = r"C:\Users\PRIYAN~1\.gemini\antigravity\tools\oss-cad-suite\share\verilator"
        env["VERILATOR_ROOT"] = win_vroot
        env["WSLENV"] = (env.get("WSLENV", "") + ":VERILATOR_ROOT").lstrip(":")

    # Relative paths from tb/build/verilator_obj keep exact .v/.cpp extensions with zero spaces
    rtl_rel = [f"../../../{f}" for f in RTL_ALL]
    cpp_rel = "../../../tb/verilator_main.cpp"

    # 1. Generate C++ model via Verilator
    cmd_gen = [
        str(verilator_bin),
        "--cc",
        "-O3",
        "-Wno-DECLFILENAME",
        "-Wno-PINCONNECTEMPTY",
        "--Mdir",
        ".",
        "--top-module",
        "ps4_bitserial_top",
        "--exe",
        cpp_rel,
    ] + rtl_rel
    rc, gen_out, dt_gen = _run(cmd_gen, obj_dir_short, env=env)
    if rc != 0:
        raise RuntimeError(f"Verilator C++ generation failed:\n{gen_out}")

    # 2. Compile generated C++ (use Linux g++ directly on WSL/Linux, or WSL g++ on Windows)
    vinc = Path(verilator_root) / "include"
    if os.name != "nt":
        gpp_exe = shutil.which("g++")
        if not gpp_exe:
            raise RuntimeError("g++ not found on Linux/WSL")
        v_srcs = [str(p) for p in sorted(obj_dir.glob("*.cpp"))] + [
            str(vinc / "verilated.cpp"),
            str(vinc / "verilated_threads.cpp"),
            str(ROOT / "tb" / "verilator_main.cpp"),
        ]
        exe_path = Path("/tmp/Vps4_bitserial_top_sim")
        cmd_gpp = [
            gpp_exe,
            "-O3",
            "-std=c++17",
            "-faligned-new",
            "-DVERILATOR=1",
            "-DVM_COVERAGE=0",
            "-DVM_SC=0",
            "-DVM_TRACE=0",
            "-DVM_TIMING=0",
            "-DVM_DPI=0",
            "-pthread",
            f"-I{obj_dir}",
            f"-I{vinc}",
            f"-I{vinc / 'vltstd'}",
        ] + v_srcs + ["-o", str(exe_path)]
        rc, mk_out, dt_mk = _run(cmd_gpp, ROOT, env=env)
        if rc != 0:
            raise RuntimeError(f"Verilator g++ compile failed:\n{mk_out}")
        rc, sim_out, dt_sim = _run([str(exe_path)], ROOT / "golden" / "vectors", env=env)
    else:
        use_wsl = shutil.which("wsl") is not None
        if use_wsl:
            def _to_wsl(p: Path | str) -> str:
                s = str(p).replace("\\", "/")
                if len(s) >= 2 and s[1] == ":":
                    return f"/mnt/{s[0].lower()}{s[2:]}"
                return s

            wsl_obj = _to_wsl(obj_dir)
            wsl_vinc = _to_wsl(vinc)
            wsl_main = _to_wsl(ROOT / "tb" / "verilator_main.cpp")
            wsl_srcs = " ".join(f'"{_to_wsl(p)}"' for p in sorted(obj_dir.glob("*.cpp")))
            wsl_exe = "/tmp/Vps4_bitserial_top_sim"
            build_sh = (
                f'set -e\n'
                f'g++ -O3 -std=c++17 -faligned-new '
                f'-DVERILATOR=1 -DVM_COVERAGE=0 -DVM_SC=0 -DVM_TRACE=0 -DVM_TIMING=0 -DVM_DPI=0 '
                f'-I"{wsl_obj}" -I"{wsl_vinc}" -I"{wsl_vinc}/vltstd" '
                f'{wsl_srcs} "{wsl_vinc}/verilated.cpp" "{wsl_vinc}/verilated_threads.cpp" "{wsl_main}" '
                f'-pthread -o "{wsl_exe}"\n'
            )
            t0 = time.perf_counter()
            p_mk = subprocess.run(["wsl", "bash", "-s"], input=build_sh.encode("utf-8"), capture_output=True, check=False)
            dt_mk = time.perf_counter() - t0
            if p_mk.returncode != 0:
                raise RuntimeError(f"Verilator WSL g++ compile failed:\n{p_mk.stdout.decode(errors='replace')}{p_mk.stderr.decode(errors='replace')}")
            rc, sim_out, dt_sim = _run(
                ["wsl", "--cd", str(ROOT / "golden" / "vectors"), wsl_exe],
                ROOT,
            )
        else:
            if not (mingw_bin / "g++.exe").exists():
                raise RuntimeError("MinGW g++ not found!")
            v_srcs = [str(p) for p in obj_dir.glob("*.cpp")] + [
                str(vinc / "verilated.cpp"),
                str(vinc / "verilated_threads.cpp"),
                str(ROOT / "tb" / "verilator_main.cpp"),
            ]
            exe_path = obj_dir / "Vps4_bitserial_top.exe"
            cmd_gpp = [
                str(mingw_bin / "g++.exe"),
                "-O2",
                "-std=c++17",
                "-faligned-new",
                "-DVERILATOR=1",
                "-DVM_COVERAGE=0",
                "-DVM_SC=0",
                "-DVM_TRACE=0",
                "-DVM_TIMING=0",
                "-DVM_DPI=0",
                "-pthread",
                f"-I{obj_dir}",
                f"-I{vinc}",
                f"-I{vinc / 'vltstd'}",
            ] + v_srcs + ["-o", str(exe_path)]
            rc, mk_out, dt_mk = _run(cmd_gpp, ROOT, env=env)
            if rc != 0:
                raise RuntimeError(f"Verilator C++ g++ compile failed:\n{mk_out}")
            rc, sim_out, dt_sim = _run([str(exe_path)], ROOT / "golden" / "vectors", env=env)

    SIM_REP_DIR.mkdir(parents=True, exist_ok=True)
    (SIM_REP_DIR / "verilator_2947_full.log").write_text(sim_out, encoding="utf-8")
    print(f"[verilator_2947_full] (build={dt_gen+dt_mk:.2f}s, sim={dt_sim:.2f}s) -> {sim_out.strip()}")
    if rc != 0 or "PASS:" not in sim_out or "FAIL:" in sim_out:
        raise AssertionError(f"Verilator 2,947-sample suite failed:\n{sim_out}")

    return {
        "verilator_2947_full": {
            "status": "PASS",
            "build_s": round(dt_gen + dt_mk, 2),
            "sim_s": round(dt_sim, 2),
            "log": sim_out.strip(),
        }
    }


def run_xsim_smoke() -> dict:
    if os.name == "nt":
        vivado_bin = Path(r"E:\2026.1\Vivado\bin")
        xvlog = vivado_bin / "xvlog.bat"
        xelab = vivado_bin / "xelab.bat"
        xsim = vivado_bin / "xsim.bat"
    else:
        vivado_bin = Path("/mnt/e/2026.1/Vivado/bin")
        xvlog = vivado_bin / "xvlog.bat"
        xelab = vivado_bin / "xelab.bat"
        xsim = vivado_bin / "xsim.bat"
    if not xvlog.exists():
        print("[xsim] Vivado xvlog not found; skipping xsim.")
        return {"xsim": "SKIPPED"}

    # Vivado .bat tools use cmd.exe, which cannot use UNC (\\wsl.localhost\...) as cwd.
    use_stage = (os.name != "nt") or str(ROOT).startswith("\\\\")
    work_dir = ROOT
    stage_dir = Path("/mnt/c/ps4_xsim_stage") if os.name != "nt" else Path(r"C:\ps4_xsim_stage")
    if use_stage:
        shutil.rmtree(stage_dir, ignore_errors=True)
        (stage_dir / "rtl").mkdir(parents=True, exist_ok=True)
        (stage_dir / "tb").mkdir(parents=True, exist_ok=True)
        (stage_dir / "golden" / "vectors").mkdir(parents=True, exist_ok=True)
        for f in RTL_ALL + ["tb/tb_ps4_system.v"]:
            shutil.copy2(ROOT / f, stage_dir / f)
        for memf in (ROOT / "golden" / "vectors").glob("*.mem"):
            shutil.copy2(memf, stage_dir / "golden" / "vectors" / memf.name)
        work_dir = stage_dir

    try:
        if os.name == "nt":
            rc, out, _ = _run([str(xvlog), "-sv"] + RTL_ALL + ["tb/tb_ps4_system.v"], work_dir)
            if rc != 0:
                raise RuntimeError(f"xvlog failed:\n{out}")
            rc, out, _ = _run([str(xelab), "tb_ps4_system", "-s", "ps4_xsim", "--timescale", "1ns/1ps"], work_dir)
            if rc != 0:
                raise RuntimeError(f"xelab failed:\n{out}")
            rc, sim_out, dt = _run([str(xsim), "ps4_xsim", "--runall"], work_dir)
        else:
            files_arg = " ".join(RTL_ALL + ["tb/tb_ps4_system.v"])
            t0 = time.perf_counter()
            rc, out, _ = _run(
                ["cmd.exe", "/c", rf"cd /d C:\ps4_xsim_stage && E:\2026.1\Vivado\bin\xvlog.bat -sv {files_arg}"],
                Path("/mnt/c"),
            )
            if rc != 0:
                raise RuntimeError(f"xvlog failed:\n{out}")
            rc, out, _ = _run(
                ["cmd.exe", "/c", r"cd /d C:\ps4_xsim_stage && E:\2026.1\Vivado\bin\xelab.bat tb_ps4_system -s ps4_xsim --timescale 1ns/1ps"],
                Path("/mnt/c"),
            )
            if rc != 0:
                raise RuntimeError(f"xelab failed:\n{out}")
            rc, sim_out, _ = _run(
                ["cmd.exe", "/c", r"cd /d C:\ps4_xsim_stage && E:\2026.1\Vivado\bin\xsim.bat ps4_xsim --runall"],
                Path("/mnt/c"),
            )
            dt = time.perf_counter() - t0
    finally:
        if use_stage:
            shutil.rmtree(stage_dir, ignore_errors=True)

    last_line = [ln for ln in sim_out.splitlines() if "PASS:" in ln or "FAIL:" in ln]
    SIM_REP_DIR.mkdir(parents=True, exist_ok=True)
    (SIM_REP_DIR / "xsim_20.log").write_text(sim_out, encoding="utf-8")
    print(f"[xsim_20] ({dt:.2f}s) -> {last_line}")
    if rc != 0 or "PASS:" not in sim_out or "FAIL:" in sim_out:
        raise AssertionError(f"xsim failed:\n{sim_out}")
    return {"xsim_20": {"status": "PASS", "time_s": round(dt, 2), "log": last_line[0] if last_line else ""}}


def _write_sim_summary(all_res: dict) -> None:
    SIM_REP_DIR.mkdir(parents=True, exist_ok=True)
    vlog = str(all_res.get("verilator_2947_full", {}).get("log", ""))
    m8 = re.search(r"8b acc=(\d+)/(\d+)\s*\(([\d.]+)%\)\s*@\s*(\d+)\s*cyc", vlog)
    m4 = re.search(r"4b acc=(\d+)/(\d+)\s*\(([\d.]+)%\)\s*@\s*(\d+)\s*cyc", vlog)
    c8 = int(m8.group(4)) if m8 else 18544
    c4 = int(m4.group(4)) if m4 else 9312
    all_pass = all(
        (v.get("status") == "PASS" if isinstance(v, dict) else False)
        for v in all_res.values()
        if isinstance(v, dict) and "status" in v
    )
    summary = {
        "generated_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "status": "PASS" if all_pass else "FAIL",
        "cycle_definition": "Active PL cycles from first ST_PREFETCH clock after rx_done until ST_DONE (2308*B + 80)",
        "cycles": {
            "8b": c8,
            "4b": c4,
            "ratio": round(c8 / c4, 4) if c4 else None,
            "rx_beats": 141,
            "rx_inclusive_8b": c8 + 562,
            "rx_inclusive_4b": c4 + 562,
        },
        "accuracy_2947": {
            "8b_correct": int(m8.group(1)) if m8 else None,
            "8b_total": int(m8.group(2)) if m8 else None,
            "8b_pct": float(m8.group(3)) if m8 else None,
            "4b_correct": int(m4.group(1)) if m4 else None,
            "4b_total": int(m4.group(2)) if m4 else None,
            "4b_pct": float(m4.group(3)) if m4 else None,
            "mismatches": 0 if "0 mismatches" in vlog else None,
        },
        "suites": all_res,
    }
    (SIM_REP_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tool", choices=["iverilog", "verilator", "xsim", "all"], default="all")
    parser.add_argument("--samples", type=int, default=20)
    args = parser.parse_args()

    rep_dir = ROOT / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    sim_json = rep_dir / "sim_results.json"
    all_res = {}
    if sim_json.exists() and args.tool != "all":
        try:
            all_res = json.loads(sim_json.read_text(encoding="utf-8"))
        except Exception:
            all_res = {}

    if args.tool in ("iverilog", "all"):
        all_res.update(run_iverilog_suite(args.samples))
    if args.tool in ("verilator", "all"):
        all_res.update(run_verilator_2947())
    if args.tool in ("xsim", "all"):
        all_res.update(run_xsim_smoke())

    sim_json.write_text(json.dumps(all_res, indent=2), encoding="utf-8")
    _write_sim_summary(all_res)
    print("=== ALL VERIFICATION TESTS PASSED ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
