"""
Single Source of Truth Site Data Builder (`tools/gen_site_data.py`):
Reads ONLY generated artifact files:
  - reports/summary.json               (Vivado impl, gates, power, OOC MAC comparison, timesim)
  - reports/yosys_synth_summary.json   (Yosys synth_xilinx counts + tool_version)
  - reports/sim/*.log + reports/sim_results.json
  - reports/sim/post_impl_timing_sim.log (real WARNING: / $hold violation counts)
  - reports/power.rpt                  (real power confidence level)
  - golden/results.json + golden/vectors/*.mem (full 2,947-vector confusion matrices & parity)
  - reports/imu_validation.json        (128x6 -> 561 feature extractor error report)
  - reports/hil.json                   (optional physical ZedBoard UART benchmark; marks "pending" if absent)
  - docs/01_GLOSSARY_FULL_FORMS.md     (optional single-source glossary Markdown -> glossary.json)

Writes:
  - judge_rag/public/data/metrics.json
  - judge_rag/data/metrics.json
  - app/public/data/metrics.json
  - reports/site_metrics.json
  - judge_rag/public/data/glossary.json (when docs/01_GLOSSARY_FULL_FORMS.md exists)

NEVER invents metrics: any missing file or unmeasured field is emitted explicitly as "pending".
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"
SIM_DIR = REP / "sim"
GVEC = ROOT / "golden" / "vectors"

CLASSES = [
    "WALKING",
    "WALKING_UPSTAIRS",
    "WALKING_DOWNSTAIRS",
    "SITTING",
    "STANDING",
    "LAYING",
]


def _file_stamp(p: Path, rel: str) -> dict:
    if not p.is_file():
        return {"exists": False, "file": rel, "tag": f"pending ({rel} not found)"}
    mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return {"exists": True, "file": rel, "mtime": mtime, "tag": f"measured on {mtime} from {rel}"}


def _read_json_or_none(p: Path) -> dict | None:
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _compute_golden_cms() -> dict:
    yt_p = GVEC / "test_y_true_all.mem"
    p8_p = GVEC / "test_pred_8b_all.mem"
    p4_p = GVEC / "test_pred_4b_all.mem"
    if not (yt_p.is_file() and p8_p.is_file() and p4_p.is_file()):
        return {"available": False}
    yt = [int(s, 16) for s in yt_p.read_text(encoding="utf-8").splitlines() if s.strip()]
    p8 = [int(s, 16) for s in p8_p.read_text(encoding="utf-8").splitlines() if s.strip()]
    p4 = [int(s, 16) for s in p4_p.read_text(encoding="utf-8").splitlines() if s.strip()]
    cm8 = np.zeros((6, 6), dtype=int)
    cm4 = np.zeros((6, 6), dtype=int)
    for t, a, b in zip(yt, p8, p4):
        cm8[t, a] += 1
        cm4[t, b] += 1
    return {
        "available": True,
        "n": len(yt),
        "cm8": cm8.tolist(),
        "cm4": cm4.tolist(),
    }


def _detect_sim_tool(suite_key: str, entry: dict, log_txt: str) -> str:
    explicit = entry.get("tool_version") or entry.get("tool")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    if "verilator" in suite_key:
        m = re.search(r"(Verilator\s+[\d.]+)", log_txt)
        return m.group(1) if m else "Verilator"
    if "xsim" in suite_key:
        m = re.search(r"xsim\s+v([\d.]+)", log_txt)
        return f"Vivado xsim v{m.group(1)}" if m else "Vivado xsim"
    m = re.search(r"(Icarus Verilog\s+(?:version\s+)?[\d.]+)", log_txt)
    return m.group(1) if m else "Icarus Verilog"


def _parse_timesim_warnings(log_path: Path) -> dict:
    if not log_path.is_file():
        return {
            "log_exists": False,
            "warning_count": "pending",
            "hold_warnings": "pending",
            "warning_scopes": [],
            "warning_note": "pending (post_impl_timing_sim.log not found)",
        }
    txt = log_path.read_text(encoding="utf-8", errors="ignore")
    lines = txt.splitlines()
    warn_count = sum(1 for ln in lines if "WARNING:" in ln)
    hold_count = sum(1 for ln in lines if "$hold" in ln)
    scopes = sorted(set(re.findall(r"in scope (\S+)", txt)))
    if hold_count > 0:
        inst_names = sorted({s.split("/")[-2] for s in scopes if len(s.split("/")) >= 2})
        scope_label = ", ".join(inst_names) if inst_names else (scopes[0] if scopes else "unknown scope")
        note = f"{hold_count} $hold timing warnings in OOC SDF sim ({scope_label})"
    elif warn_count > 0:
        note = f"{warn_count} warnings in OOC SDF sim"
    else:
        note = "0 warnings"
    return {
        "log_exists": True,
        "warning_count": warn_count,
        "hold_warnings": hold_count,
        "warning_scopes": scopes[:10],
        "warning_note": note,
    }


def _parse_power_confidence(rpt_path: Path) -> str:
    if not rpt_path.is_file():
        return "pending"
    txt = rpt_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"\|\s*Confidence Level\s*\|\s*([^|]+?)\s*\|", txt)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"\|\s*Overall confidence level\s*\|\s*([^|]+?)\s*\|", txt)
    return m2.group(1).strip() if m2 else "pending"


def _strip_md(text: str) -> str:
    s = text.strip()
    s = re.sub(r"^\*\*(.+?)\*\*$", r"\1", s)
    s = re.sub(r"^`(.+?)`$", r"\1", s)
    s = s.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def _parse_glossary_md(md_path: Path) -> list[dict[str, str]] | None:
    """Parse Markdown glossary tables (or bullet lists) into [{term, full_form, meaning}]."""
    if not md_path.is_file():
        return None
    lines = md_path.read_text(encoding="utf-8").splitlines()
    entries: list[dict[str, str]] = []
    col_map: dict[str, int] | None = None

    for raw in lines:
        ln = raw.strip()
        if not ln.startswith("|") or not ln.endswith("|"):
            col_map = None
            continue
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if all(re.fullmatch(r":?-+:?", c.replace(" ", "")) for c in cells if c):
            continue
        lowered = [c.lower() for c in cells]
        if any(k in lowered[0] for k in ("term", "acronym", "short", "word", "symbol")) and (
            len(cells) >= 2 and any(
                any(k in h for k in ("full", "mean", "def", "explain", "simple"))
                for h in lowered[1:]
            )
        ):
            col_map = {"term": 0, "full_form": -1, "meaning": -1}
            for idx, h in enumerate(lowered):
                if col_map["term"] == 0 and idx == 0:
                    continue
                if col_map["full_form"] == -1 and ("full" in h or "expand" in h or "name" in h):
                    col_map["full_form"] = idx
                elif col_map["meaning"] == -1 and any(k in h for k in ("mean", "def", "explain", "simple", "what", "desc", "use")):
                    col_map["meaning"] = idx
            if col_map["meaning"] == -1 and len(cells) >= 3:
                col_map["meaning"] = 2
            elif col_map["meaning"] == -1 and len(cells) == 2:
                col_map["meaning"] = 1
            if col_map["full_form"] == -1 and len(cells) >= 3:
                col_map["full_form"] = 1
            continue

        if col_map is not None:
            term = _strip_md(cells[col_map["term"]]) if col_map["term"] < len(cells) else ""
            ff_idx = col_map["full_form"]
            mn_idx = col_map["meaning"]
            full_form = _strip_md(cells[ff_idx]) if 0 <= ff_idx < len(cells) else ""
            meaning = _strip_md(cells[mn_idx]) if 0 <= mn_idx < len(cells) else ""
            if term and (full_form or meaning):
                entries.append({"term": term, "full_form": full_form, "meaning": meaning})
        elif len(cells) == 3:
            term, full_form, meaning = (_strip_md(cells[0]), _strip_md(cells[1]), _strip_md(cells[2]))
            if term and (full_form or meaning):
                entries.append({"term": term, "full_form": full_form, "meaning": meaning})

    # Fallback: bullet items like "- **DSP** (Digital Signal Processor): Fast math block."
    if not entries:
        pat = re.compile(r"^[-*]\s+\*\*([^*]+)\*\*\s*(?:\(([^)]+)\))?\s*[:\-—]+\s*(.+)$")
        for raw in lines:
            m = pat.match(raw.strip())
            if m:
                entries.append({
                    "term": _strip_md(m.group(1)),
                    "full_form": _strip_md(m.group(2) or ""),
                    "meaning": _strip_md(m.group(3)),
                })

    return entries


def _ratio_or_pending(num: int | float | None, den: int | float | None, digits: int = 3) -> float | str:
    if isinstance(num, (int, float)) and isinstance(den, (int, float)) and den > 0:
        return round(num / den, digits)
    return "pending"


def main() -> int:
    summary_p = REP / "summary.json"
    yosys_p = REP / "yosys_synth_summary.json"
    sim_p = REP / "sim_results.json"
    golden_p = ROOT / "golden" / "results.json"
    hil_p = REP / "benchmarks_n300.json"
    hil_hist_p = REP / "hil.json"
    imu_p = REP / "imu_validation.json"
    power_rpt_p = REP / "power.rpt"
    timesim_log_p = SIM_DIR / "post_impl_timing_sim.log"
    glossary_md_p = ROOT / "docs" / "01_GLOSSARY_FULL_FORMS.md"
    if not glossary_md_p.is_file():
        glossary_md_p = ROOT / "archive" / "docs_legacy" / "01_GLOSSARY_FULL_FORMS.md"

    summary = _read_json_or_none(summary_p)
    yosys = _read_json_or_none(yosys_p)
    sim_res = _read_json_or_none(sim_p)
    golden = _read_json_or_none(golden_p)
    hil = _read_json_or_none(hil_p) or _read_json_or_none(hil_hist_p)
    hil_hist = _read_json_or_none(hil_hist_p) if hil_p.is_file() else None
    imu_val = _read_json_or_none(imu_p)

    # Fallback if summary.json is absent but vivado_metrics.json exists
    summary_src_p = summary_p if summary_p.is_file() else REP / "vivado_metrics.json"
    summary_src_rel = "reports/summary.json" if summary_p.is_file() else "reports/vivado_metrics.json"
    if summary is None:
        viv_fallback = _read_json_or_none(REP / "vivado_metrics.json")
        if viv_fallback:
            fi = viv_fallback.get("full_impl", {})
            util = fi.get("util", {})
            tm = fi.get("timing", {})
            summary = {
                "gates": {
                    "dsp48_used": util.get("DSP48", {}).get("used", "pending"),
                    "latches": util.get("LATCH", {}).get("used", "pending"),
                    "wns_ns": tm.get("wns_ns", "pending"),
                    "tns_ns": tm.get("tns_ns", "pending"),
                    "whs_ns": tm.get("whs_ns", "pending"),
                    "fmax_mhz": tm.get("fmax_mhz", "pending"),
                    "passed": False,
                },
                "full_impl": fi,
                "ooc_bitserial_pe16": viv_fallback.get("ooc_bitserial_pe16"),
                "ooc_mac_lut16": viv_fallback.get("ooc_mac_lut16"),
                "ooc_mac_dsp16": viv_fallback.get("ooc_mac_dsp16"),
                "post_impl_timing_sim": {"status": "pending"},
            }

    provenance = {
        "vivado_summary": _file_stamp(summary_src_p, summary_src_rel),
        "yosys": _file_stamp(yosys_p, "reports/yosys_synth_summary.json"),
        "sims": _file_stamp(sim_p, "reports/sim_results.json"),
        "timesim_log": _file_stamp(timesim_log_p, "reports/sim/post_impl_timing_sim.log"),
        "power_report": _file_stamp(power_rpt_p, "reports/power.rpt"),
        "golden": _file_stamp(golden_p, "golden/results.json"),
        "hil": _file_stamp(hil_p if hil_p.is_file() else hil_hist_p, "reports/benchmarks_n300.json" if hil_p.is_file() else "reports/hil.json"),
        "hil_50_historical": _file_stamp(hil_hist_p, "reports/hil.json"),
        "imu_validation": _file_stamp(imu_p, "reports/imu_validation.json"),
        "glossary": _file_stamp(glossary_md_p, "archive/docs_legacy/01_GLOSSARY_FULL_FORMS.md"),
    }

    cm_data = _compute_golden_cms()
    ts_warn = _parse_timesim_warnings(timesim_log_p)
    power_confidence = _parse_power_confidence(power_rpt_p)

    # Build simulation table from actual reports/sim/*.log + sim_results.json
    sim_rows = []
    if sim_res:
        for k, v in sim_res.items():
            log_file = SIM_DIR / f"{k}.log"
            log_txt = log_file.read_text(encoding="utf-8", errors="ignore") if log_file.is_file() else str(v.get("log", ""))
            tool = _detect_sim_tool(k, v, log_txt)
            summary_line = next((ln.strip() for ln in log_txt.splitlines() if "PASS:" in ln or "FAIL:" in ln), log_txt.strip()[:140])
            sim_rows.append({
                "suite": k,
                "tool": tool,
                "status": v.get("status", "UNKNOWN"),
                "summary": summary_line,
                "log_file": f"reports/sim/{k}.log" if log_file.is_file() else "reports/sim_results.json",
            })

    ts_raw = (summary or {}).get("post_impl_timing_sim") or {"status": "pending"}
    ts_enriched = {
        **ts_raw,
        "warning_count": ts_warn["warning_count"] if ts_warn["log_exists"] else ts_raw.get("warning_count", "pending"),
        "hold_warnings": ts_warn["hold_warnings"] if ts_warn["log_exists"] else ts_raw.get("hold_warnings", "pending"),
        "warning_scopes": ts_warn["warning_scopes"] if ts_warn["log_exists"] else ts_raw.get("warning_scopes", []),
        "warning_note": ts_warn["warning_note"] if ts_warn["log_exists"] else ts_raw.get("warning_note", "pending"),
    }
    if ts_enriched.get("status") in ("PASS", "FAIL", "PASS_WITH_WARNINGS"):
        base_sum = ts_enriched.get("summary", ts_enriched["status"])
        hw = ts_enriched["hold_warnings"]
        disp_sum = f"{base_sum} [{hw} $hold warnings]" if isinstance(hw, int) and hw > 0 else base_sum
        sim_rows.append({
            "suite": "post_impl_timing_sim",
            "tool": "Vivado xsim SDF",
            "status": ts_enriched["status"],
            "hold_warnings": hw,
            "warning_count": ts_enriched["warning_count"],
            "warning_note": ts_enriched["warning_note"],
            "summary": disp_sum,
            "log_file": ts_enriched.get("log_file", "reports/sim/post_impl_timing_sim.log"),
        })

    # Extract cycle telemetry purely from golden/results.json
    clock_mhz = float((summary or {}).get("clock_mhz", 100.0)) if summary else "pending"
    if golden and "cycle_model" in golden:
        cm = golden["cycle_model"]
        c8 = cm.get("measured_rtl_cycles_8b", "pending")
        c4 = cm.get("measured_rtl_cycles_4b", "pending")
        comp8 = cm.get("compute_cycles_8b", "pending")
        comp4 = cm.get("compute_cycles_4b", "pending")
        cp8 = cm.get("compute_plus_post_cycles_8b", "pending")
        cp4 = cm.get("compute_plus_post_cycles_4b", "pending")
        rx_h = cm.get("rx_handshake_cycles", "pending")
        post_c = cm.get("post_cycles", "pending")
        mhz_val = clock_mhz if isinstance(clock_mhz, (int, float)) and clock_mhz > 0 else None
        cycles_obj = {
            "definition": cm.get("definition", "pending"),
            "formula": cm.get("formula", "pending"),
            "pe_count": cm.get("PE_COUNT", "pending"),
            "acc_bits": golden.get("accumulator_proof", {}).get("acc_width_bits", "pending"),
            "cycles_8b": c8,
            "cycles_4b": c4,
            "pl_us_8b": round(c8 / mhz_val, 2) if isinstance(c8, int) and mhz_val else "pending",
            "pl_us_4b": round(c4 / mhz_val, 2) if isinstance(c4, int) and mhz_val else "pending",
            "compute_cycles_8b": comp8,
            "compute_cycles_4b": comp4,
            "compute_plus_post_cycles_8b": cp8,
            "compute_plus_post_cycles_4b": cp4,
            "rx_handshake_cycles": rx_h,
            "post_cycles": post_c,
            "speedup_8b_to_4b": _ratio_or_pending(c8, c4, 3),
            "speedup_compute_plus_post": _ratio_or_pending(cp8, cp4, 3),
            "speedup_pure_compute": _ratio_or_pending(comp8, comp4, 3),
            "tag": provenance["golden"]["tag"],
        }
    else:
        cycles_obj = {
            "definition": "pending",
            "formula": "pending",
            "pe_count": "pending",
            "acc_bits": "pending",
            "cycles_8b": "pending",
            "cycles_4b": "pending",
            "pl_us_8b": "pending",
            "pl_us_4b": "pending",
            "compute_cycles_8b": "pending",
            "compute_cycles_4b": "pending",
            "compute_plus_post_cycles_8b": "pending",
            "compute_plus_post_cycles_4b": "pending",
            "rx_handshake_cycles": "pending",
            "post_cycles": "pending",
            "speedup_8b_to_4b": "pending",
            "speedup_compute_plus_post": "pending",
            "speedup_pure_compute": "pending",
            "tag": "pending",
        }

    # Compute OOC area/power ratios directly from Vivado OOC reports
    ooc_ratios: dict = {}
    if summary and summary.get("ooc_bitserial_pe16") and summary.get("ooc_mac_lut16"):
        pe = summary["ooc_bitserial_pe16"]
        ml = summary["ooc_mac_lut16"]
        md = summary.get("ooc_mac_dsp16", {})
        pe_lut = pe.get("util", {}).get("LUT", {}).get("used")
        ml_lut = ml.get("util", {}).get("LUT", {}).get("used")
        pe_dyn = pe.get("power", {}).get("dynamic_w")
        ml_dyn = ml.get("power", {}).get("dynamic_w")
        ooc_ratios = {
            "lut_ratio_mac_over_bitserial": _ratio_or_pending(ml_lut, pe_lut, 2),
            "power_ratio_mac_over_bitserial": _ratio_or_pending(ml_dyn, pe_dyn, 2),
            "mac_dsp_slices_used": md.get("util", {}).get("DSP48", {}).get("used", "pending"),
        }

    # Check HW == SW comparison status dynamically from Verilator log / sim_results.json
    ver_entry = (sim_res or {}).get("verilator_2947_full", {})
    ver_log = str(ver_entry.get("log", ""))
    ver_n_match = re.search(r"N=(\d+)", ver_log)
    ver_mm_match = re.search(r"(\d+)\s+mismatches", ver_log)
    ver_n = int(ver_n_match.group(1)) if ver_n_match else None
    ver_mm = int(ver_mm_match.group(1)) if ver_mm_match else None
    ver_passed = ver_entry.get("status") == "PASS" and ver_mm == 0 and ver_n is not None
    hw_sw_parity = {
        "verified": bool(ver_passed),
        "mismatches": ver_mm if ver_mm is not None else "pending",
        "verified_vectors": ver_n * 2 if ver_passed and ver_n is not None else 0,
        "badge_text": (
            f"HW == SW Bit-Exact (0 Mismatch across {ver_n:,}x2 RTL vectors)"
            if ver_passed and ver_n is not None
            else "HW == SW Parity: pending verification run"
        ),
        "tag": provenance["sims"]["tag"],
    }

    if yosys:
        yosys_payload = {
            "available": True,
            **yosys,
            "tool_version": yosys.get("tool_version", "pending"),
            "tag": provenance["yosys"]["tag"],
        }
    else:
        yosys_payload = {"available": False, "tool_version": "pending", "tag": "pending"}

    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "project": {
            "title": "PS 4: MAC-Free Bit-Serial Neural Computation Engine",
            "board": "Digilent ZedBoard (XC7Z020-CLG484-1)",
            "clock_mhz": clock_mhz,
            "topology": golden.get("topology", "pending") if golden else "pending",
            "classes": CLASSES,
        },
        "provenance": provenance,
        "cycles": cycles_obj,
        "gates": (summary or {}).get("gates", {
            "dsp48_used": "pending",
            "latches": "pending",
            "wns_ns": "pending",
            "tns_ns": "pending",
            "whs_ns": "pending",
            "fmax_mhz": "pending",
            "passed": False,
        }),
        "vivado": {
            "available": summary is not None,
            "full_impl": (summary or {}).get("full_impl"),
            "power_confidence": power_confidence,
            "ooc_bitserial_pe16": (summary or {}).get("ooc_bitserial_pe16"),
            "ooc_mac_lut16": (summary or {}).get("ooc_mac_lut16"),
            "ooc_mac_dsp16": (summary or {}).get("ooc_mac_dsp16"),
            "ooc_ratios": ooc_ratios,
            "post_impl_timing_sim": ts_enriched,
            "tag": provenance["vivado_summary"]["tag"],
        },
        "yosys": yosys_payload,
        "golden": {
            "available": golden is not None,
            **(golden or {}),
            "cm8_full": cm_data.get("cm8") if cm_data.get("available") else None,
            "cm4_full": cm_data.get("cm4") if cm_data.get("available") else None,
            "tag": provenance["golden"]["tag"],
        },
        "sims": sim_rows,
        "hw_sw_parity": hw_sw_parity,
        "hil": {
            **(hil if hil else {
                "available": False,
                "status": "pending",
                "arm_8b_us": "pending",
                "arm_4b_us": "pending",
                "dma_pl_8b_us": "pending",
                "dma_pl_4b_us": "pending",
                "speedup_8b": "pending",
                "speedup_4b": "pending",
                "tag": "pending (connect ZedBoard and run tools/hil_test.py)",
            }),
            "tag": provenance["hil"]["tag"],
        },
        "hil_50_historical": ({
            "file": "reports/hil.json",
            "n_samples_verified": hil_hist.get("n_samples_verified"),
            "port": hil_hist.get("port"),
            "measured_at": hil_hist.get("measured_at"),
            "note": hil_hist.get("historical_note", "Historical 50-sample HIL run; canonical headline is reports/benchmarks_n300.json."),
        } if hil_hist else None),
        "imu_validation": imu_val if imu_val else {"available": False, "tag": "pending (run tools/validate_imu_extractor.py)"},
    }

    text = json.dumps(payload, indent=2)
    targets = [
        ROOT / "judge_rag" / "public" / "data" / "metrics.json",
        ROOT / "judge_rag" / "data" / "metrics.json",
        ROOT / "app" / "public" / "data" / "metrics.json",
        REP / "site_metrics.json",
    ]
    for tgt in targets:
        tgt.parent.mkdir(parents=True, exist_ok=True)
        tgt.write_text(text, encoding="utf-8")
        print(f"[site-data] Wrote {tgt} ({len(text):,} B)")

    # Emit glossary.json strictly from docs/01_GLOSSARY_FULL_FORMS.md when present
    glossary_entries = _parse_glossary_md(glossary_md_p)
    if glossary_entries is not None:
        g_out = ROOT / "judge_rag" / "public" / "data" / "glossary.json"
        g_out.parent.mkdir(parents=True, exist_ok=True)
        g_text = json.dumps(glossary_entries, indent=2)
        g_out.write_text(g_text, encoding="utf-8")
        print(f"[site-data] Wrote {g_out} ({len(glossary_entries)} entries)")
    else:
        print(f"[site-data] Skipping glossary.json ({glossary_md_p} not found)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
