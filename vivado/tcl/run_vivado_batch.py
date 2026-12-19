"""
Batch Vivado runner:
  1. Packages ps4_bitserial_top as a Vivado Custom IP (package_ip.tcl).
  2. Builds Zynq7 Block Design + runs Synth + Impl + Bitstream + hard DSP/Timing/Latch gates (build_bd_and_impl.tcl).
  3. Runs OOC PE-vs-MAC comparison (compare_mac_vivado.tcl) for area & power tables.
  4. Enforces strict gates (missing logs/reports fail loudly; WNS >= 0, TNS == 0, WHS >= 0, DSP48 == 0, Latches == 0).
  5. Parses post_impl_timing_sim.log honestly (x_states, cycles, WARNING:/$hold counts) into reports/summary.json.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
REP_DIR = ROOT / "reports"
SIM_LOG_DIR = REP_DIR / "sim"


def _find_vivado() -> Path:
    env_v = os.environ.get("VIVADO_BAT") or os.environ.get("VIVADO_BIN")
    if env_v and Path(env_v).exists():
        return Path(env_v)
    native = shutil.which("vivado") or shutil.which("vivado.bat")
    if native:
        return Path(native)
    return Path(r"E:\2026.1\Vivado\bin\vivado.bat")


VIVADO_BAT = _find_vivado()


def _run_vivado(tcl_path: Path, log_path: Path, tcl_args: list[str] | None = None) -> str:
    if not VIVADO_BAT.exists():
        raise FileNotFoundError(
            f"Vivado not found at {VIVADO_BAT}. Set VIVADO_BIN / VIVADO_BAT or add vivado to PATH."
        )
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
        "LATCH": r"\|\s*Register as Latch\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*([\d.]+)\s*\|",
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


def _check_run_logs_and_drc(require_files: bool = True) -> dict:
    """Enforce zero critical warnings, zero latch warnings, and zero DRC errors.
    NEVER silently converts missing runme.log / drc.rpt into 0!
    """
    proj_runs = ROOT / "vivado" / "project" / "ps4_zedboard" / "ps4_zedboard.runs"
    synth_log = proj_runs / "synth_1" / "runme.log"
    impl_log = proj_runs / "impl_1" / "runme.log"

    def _scan_runme(p: Path) -> dict:
        if not p.is_file():
            return {"exists": False, "critical_warnings": -1, "latch_warnings": -1, "status": "missing"}
        txt = p.read_text(encoding="utf-8", errors="ignore")
        crits = re.findall(r"^CRITICAL WARNING:.*$", txt, re.MULTILINE)
        latches = re.findall(r"inferring latch|REGISTER\.LATCH", txt, re.IGNORECASE)
        return {
            "exists": True,
            "critical_warnings": len(crits),
            "latch_warnings": len(latches),
            "crit_lines": crits[:5],
            "status": "ok",
        }

    s_info = _scan_runme(synth_log)
    i_info = _scan_runme(impl_log)

    drc_rpt = REP_DIR / "drc.rpt"
    if drc_rpt.is_file():
        drc_txt = drc_rpt.read_text(encoding="utf-8", errors="ignore")
        err_rows = re.findall(r"^\|\s*\S+\s*\|\s*Error\s*\|", drc_txt, re.MULTILINE)
        drc_errs = len(err_rows)
        drc_status = "ok"
    else:
        drc_errs = -1
        drc_status = "missing"

    missing = []
    if not s_info["exists"]:
        missing.append(str(synth_log))
    if not i_info["exists"]:
        missing.append(str(impl_log))
    if drc_status == "missing":
        missing.append(str(drc_rpt))
    if require_files and missing:
        raise RuntimeError(
            "HARD GATE FAILED: Missing required Vivado log/report file(s); refusing to report 0 warnings/errors: "
            + ", ".join(missing)
        )

    if s_info["exists"] and s_info["critical_warnings"] > 0:
        raise RuntimeError(f"HARD GATE: synth_1 has critical warnings: {s_info['crit_lines']}")
    if i_info["exists"] and i_info["critical_warnings"] > 0:
        raise RuntimeError(f"HARD GATE: impl_1 has critical warnings: {i_info['crit_lines']}")
    if (s_info["exists"] and s_info["latch_warnings"] > 0) or (i_info["exists"] and i_info["latch_warnings"] > 0):
        raise RuntimeError(f"HARD GATE: Latch warning detected! synth={s_info}, impl={i_info}")
    if drc_errs > 0:
        raise RuntimeError(f"HARD GATE: DRC reported {drc_errs} errors in {drc_rpt}")

    latch_warn_total = (
        s_info["latch_warnings"] + i_info["latch_warnings"]
        if s_info["exists"] and i_info["exists"]
        else -1
    )

    return {
        "synth_critical_warnings": s_info["critical_warnings"],
        "impl_critical_warnings": i_info["critical_warnings"],
        "synth_log_status": s_info["status"],
        "impl_log_status": i_info["status"],
        "latch_warnings": latch_warn_total,
        "drc_errors": drc_errs,
        "drc_status": drc_status,
    }


def _short_path(p: Path) -> str:
    if os.name != "nt":
        return str(p)
    import ctypes
    buf = ctypes.create_unicode_buffer(512)
    res = ctypes.windll.kernel32.GetShortPathNameW(str(p), buf, 512)
    return buf.value if res else str(p)


def _parse_timesim_log(log_text: str, log_rel: str = "reports/sim/post_impl_timing_sim.log") -> dict:
    """Parse post_impl_timing_sim.log honestly without hardcoding counts."""
    lines = log_text.splitlines()
    pass_line = next((ln.strip() for ln in lines if "PASS:" in ln), "")
    has_fail = any("FAIL:" in ln for ln in lines)

    warn_count = sum(1 for ln in lines if "WARNING:" in ln)
    hold_count = sum(1 for ln in lines if "$hold" in ln)
    scopes = sorted(set(re.findall(r"in scope (\S+)", log_text)))

    m_x = re.search(r"(\d+)\s+X-states", pass_line)
    m_c8 = re.search(r"8b\s+pred=\d+\s*@\s*(\d+)\s*cyc", pass_line)
    m_c4 = re.search(r"4b\s+pred=\d+\s*@\s*(\d+)\s*cyc", pass_line)

    x_states: int | str = int(m_x.group(1)) if m_x else "pending"
    cyc_8b: int | str = int(m_c8.group(1)) if m_c8 else "pending"
    cyc_4b: int | str = int(m_c4.group(1)) if m_c4 else "pending"

    if hold_count > 0:
        insts = sorted({s.split("/")[-2] for s in scopes if len(s.split("/")) >= 2})
        scope_label = ", ".join(insts) if insts else (scopes[0] if scopes else "unknown")
        warn_note = f"{hold_count} $hold timing warnings in OOC SDF sim ({scope_label})"
    elif warn_count > 0:
        warn_note = f"{warn_count} warnings in OOC SDF sim"
    else:
        warn_note = "0 warnings"

    status = "FAIL" if (has_fail or not pass_line) else "PASS"
    return {
        "status": status,
        "x_states": x_states,
        "cycles_8b": cyc_8b,
        "cycles_4b": cyc_4b,
        "warning_count": warn_count,
        "hold_warnings": hold_count,
        "warning_scopes": scopes[:10],
        "warning_note": warn_note,
        "log_file": log_rel,
        "summary": pass_line,
    }


def run_post_impl_timing_sim() -> dict:
    """Export routed post-impl Verilog + SDF for ps4_bitserial_top and run xsim @ 100 MHz."""
    tcl_dir = ROOT / "vivado" / "tcl"
    SIM_LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = SIM_LOG_DIR / "post_impl_timing_sim.log"

    _run_vivado(tcl_dir / "post_impl_timing_sim.tcl", REP_DIR / "vivado_timesim_export.log")

    stage_dir = ROOT / "tb" / "build" / "timesim"
    stage_short = Path(_short_path(stage_dir.resolve()))
    for vec_f in ("test_x_8b_all.mem", "test_x_4b_all.mem", "test_pred_8b_all.mem", "test_pred_4b_all.mem", "test_y_true_all.mem"):
        shutil.copy2(ROOT / "golden" / "vectors" / vec_f, stage_dir / vec_f)
    shutil.copy2(ROOT / "tb" / "tb_post_impl_timing.v", stage_dir / "tb_post_impl_timing.v")

    vivado_root = VIVADO_BAT.parent.parent
    glbl_v = vivado_root / "data" / "verilog" / "src" / "glbl.v"
    if not glbl_v.exists():
        cands = list(vivado_root.rglob("glbl.v"))
        if not cands:
            raise FileNotFoundError(f"glbl.v not found under {vivado_root}")
        glbl_v = cands[0]

    ext = ".bat" if os.name == "nt" else ""
    xvlog = VIVADO_BAT.parent / f"xvlog{ext}"
    xelab = VIVADO_BAT.parent / f"xelab{ext}"
    xsim = VIVADO_BAT.parent / f"xsim{ext}"

    def _exec(cmd: list[str]) -> str:
        p = subprocess.run(cmd, cwd=str(stage_short), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
        out = p.stdout + "\n" + p.stderr
        if p.returncode != 0:
            raise RuntimeError(f"Timing sim step failed ({p.returncode}): {' '.join(cmd)}\n{out}")
        return out

    o1 = _exec([str(xvlog), "-v", "1", "ps4_bitserial_top_timesim.v", "tb_post_impl_timing.v", str(glbl_v)])
    o2 = _exec([str(xelab), "tb_post_impl_timing", "glbl", "-L", "simprims_ver", "-maxdelay", "-timescale", "1ns/1ps", "-s", "ps4_timesim"])
    o3 = _exec([str(xsim), "ps4_timesim", "--runall"])

    full_log = o1 + "\n--- ELAB ---\n" + o2 + "\n--- XSIM ---\n" + o3
    log_path.write_text(full_log, encoding="utf-8")
    parsed = _parse_timesim_log(full_log, "reports/sim/post_impl_timing_sim.log")
    if parsed["status"] != "PASS":
        raise RuntimeError(f"Post-implementation timing simulation failed! See {log_path}\n{o3[-2000:]}")
    print(f"[timesim] {parsed['summary']} | warnings={parsed['warning_count']} ($hold={parsed['hold_warnings']})")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ooc-only", action="store_true", help="Skip package_ip/build_bd if already built; run OOC compare & parse all metrics")
    parser.add_argument("--skip-timesim", action="store_true", help="Skip post-impl SDF timing simulation")
    parser.add_argument("--timesim-only", action="store_true", help="Run only post-impl SDF timing simulation & refresh summary JSON")
    parser.add_argument("--ooc-tags", nargs="*", default=["bitserial_pe16", "mac_lut16", "mac_dsp16"], help="Which OOC tags to re-run")
    args = parser.parse_args()

    REP_DIR.mkdir(parents=True, exist_ok=True)
    tcl_dir = ROOT / "vivado" / "tcl"

    if not args.timesim_only:
        if not args.ooc_only:
            _run_vivado(tcl_dir / "package_ip.tcl", REP_DIR / "vivado_package_ip.log")
            _run_vivado(tcl_dir / "build_bd_and_impl.tcl", REP_DIR / "vivado_build_impl.log")

        for ooc_tag in args.ooc_tags:
            _run_vivado(
                tcl_dir / "compare_mac_vivado.tcl",
                REP_DIR / f"vivado_ooc_{ooc_tag}.log",
                tcl_args=[ooc_tag],
            )

    gate_info = _check_run_logs_and_drc(require_files=True)
    timesim_info = {"status": "SKIPPED"} if args.skip_timesim else run_post_impl_timing_sim()

    full_util = _parse_util(REP_DIR / "vivado_impl_utilization.rpt")
    full_timing = _parse_timing(REP_DIR / "vivado_timing_summary.rpt")
    full_power = _parse_power(REP_DIR / "vivado_power.rpt")

    # Enforce Python-level hard gates on parsed implementation reports
    dsp_used = int(full_util["DSP48"]["used"]) if "DSP48" in full_util else -1
    latches_used = int(full_util["LATCH"]["used"]) if "LATCH" in full_util else -1
    wns_ns = full_timing.get("wns_ns")
    tns_ns = full_timing.get("tns_ns")
    whs_ns = full_timing.get("whs_ns")
    fmax_mhz = full_timing.get("fmax_mhz")

    if dsp_used != 0:
        raise RuntimeError(f"HARD GATE FAILED: DSP48 used = {dsp_used} != 0")
    if latches_used != 0:
        raise RuntimeError(f"HARD GATE FAILED: Register as Latch = {latches_used} != 0")
    if wns_ns is None or tns_ns is None or whs_ns is None:
        raise RuntimeError(f"HARD GATE FAILED: Could not parse WNS/TNS/WHS from vivado_timing_summary.rpt: {full_timing}")
    if wns_ns < 0.0 or tns_ns != 0.0 or whs_ns < 0.0:
        raise RuntimeError(f"HARD GATE FAILED: timing WNS={wns_ns} TNS={tns_ns} WHS={whs_ns}")

    metrics = {
        "full_impl": {
            "util": full_util,
            "timing": full_timing,
            "power": full_power,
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

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "part": "xc7z020clg484-1",
        "clock_mhz": 100.0,
        "xdc_source": "vivado/xdc/zedboard_ps4.xdc (from official Digilent Zedboard-Master.xdc)",
        "source_reports": [
            "reports/utilization.rpt",
            "reports/timing_summary.rpt",
            "reports/power.rpt",
            "reports/drc.rpt",
            "reports/methodology.rpt",
            "reports/vivado_metrics.json",
            "reports/sim/post_impl_timing_sim.log",
        ],
        "gates": {
            "dsp48_used": dsp_used,
            "latches": latches_used,
            "wns_ns": wns_ns,
            "tns_ns": tns_ns,
            "whs_ns": whs_ns,
            "fmax_mhz": fmax_mhz if fmax_mhz is not None else "pending",
            **gate_info,
            "passed": True,
        },
        "full_impl": metrics["full_impl"],
        "ooc_bitserial_pe16": metrics["ooc_bitserial_pe16"],
        "ooc_mac_lut16": metrics["ooc_mac_lut16"],
        "ooc_mac_dsp16": metrics["ooc_mac_dsp16"],
        "post_impl_timing_sim": timesim_info,
    }
    (REP_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[vivado] Metrics parsed to reports/summary.json and reports/vivado_metrics.json")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
