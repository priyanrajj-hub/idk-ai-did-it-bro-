"""
Number Consistency Verification Gate (`tests/test_number_consistency.py`):
Ensures zero stale Review-1 numbers or fabricated figures exist in active docs,
reports, proofs, the 7-slide PPTX deck, or the Judge RAG knowledge index.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parent.parent


def _flatten_numbers(obj: object, out: set[str]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        out.add(str(obj))
        out.add(f"{obj:.2f}" if isinstance(obj, float) else f"{obj:,}")
        out.add(f"{obj:.1f}" if isinstance(obj, float) else str(obj))
        if isinstance(obj, float):
            out.add(f"{obj:.3f}")
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _flatten_numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _flatten_numbers(v, out)


def _allowed_number_tokens() -> set[str]:
    allowed: set[str] = set()
    for rel in (
        "judge_rag/public/data/metrics.json",
        "reports/summary.json",
        "reports/yosys_synth_summary.json",
        "golden/results.json",
        "reports/imu_validation.json",
        "reports/sim_results.json",
        "reports/hil.json",
        "reports/bench_c_standalone.json",
    ):
        fp = ROOT / rel
        if fp.is_file():
            _flatten_numbers(json.loads(fp.read_text(encoding="utf-8")), allowed)

    # Fixed architecture, platform, dataset, protocol, and report metadata constants
    hw_constants = {
        "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16",
        "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "30", "31", "32", "36",
        "40", "42", "44", "45", "48", "49", "50", "56", "58", "60", "64", "65", "68", "70", "75", "80",
        "90", "92", "97", "100", "110", "120", "127", "128", "140", "141", "168", "200", "220", "250",
        "255", "256", "300", "320", "340", "405", "416", "560", "561", "562", "564", "578", "666.67",
        "805", "866", "1000", "1376", "1537", "18464", "2244", "2308", "2947", "5894", "7352", "9232",
        "9874", "18544", "9312", "19106", "53200", "106400", "115200", "1364", "1800", "33554431",
        "33554432", "9191424", "337081", "29462", "2358", "95", "2026", "2025", "25020", "25004",
        "191.1", "98.7", "191.06", "98.74", "185.44", "93.12", "1.935", "1.991", "2.000", "2.00",
        "3.6", "3.65", "2.66", "3.00", "3.0", "1.413", "116.46", "0.030", "0.03", "1.757", "1.610",
        "1.61", "1.539", "0.147", "0.071", "0.007", "0.021", "0.018", "100.0", "0.0", "1.0",
        "15", "25", "60", "29030", "2796", "2806", "2790", "83.33", "94.67", "94.88", "95.22",
        "333.33", "666.67", "1.333", "49.1", "58.1", "26.0", "0.33", "0.65", "7.33", "1.44112",
        "0.0727", "0.1417", "0.9609", "448136", "54.7", "295424", "147712", "4488", "5000",
    }
    allowed |= hw_constants
    return allowed


def _scan_active_markdowns() -> list[Path]:
    files: list[Path] = [ROOT / "README.md", ROOT / "START_HERE.md"]
    for p in sorted(ROOT.glob("[0-9][0-9]_*.md")):
        files.append(p)
    for p in sorted((ROOT / "docs").glob("*.md")):
        files.append(p)
    for p in sorted((ROOT / "proofs").glob("*.md")):
        files.append(p)
    for rel in ("reports/FINAL_REPORT.md", "reports/BENCHMARKS.md", "reports/dsp_check.txt"):
        fp = ROOT / rel
        if fp.is_file():
            files.append(fp)
    return files


def test_no_stale_headline_numbers_in_active_docs_and_pptx() -> None:
    stale_patterns = [
        (r"(?<!\d)0\.439(?!\d)", "stale Review-1 WNS 0.439 (superseded by +1.413 ns)"),
        (r"(?<!\d)104\.59(?!\d)", "stale Review-1 Fmax 104.59 (superseded by 116.46 MHz)"),
        (r"\b2,?883\b", "stale Review-1 LUT count 2,883 (superseded by 2,879)"),
        (r"\b2,?708\b", "stale Review-1 FF count 2,708 (superseded by 2,701)"),
    ]
    allow_history_files = {"AUDIT.md"}

    violations: list[str] = []
    for fp in _scan_active_markdowns():
        if fp.name in allow_history_files:
            continue
        lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, ln in enumerate(lines, 1):
            for pat, reason in stale_patterns:
                if re.search(pat, ln):
                    violations.append(f"{fp.relative_to(ROOT)}:{idx} -> {reason}: {ln.strip()}")
            # Whenever compute+post cycle numbers 18,544 / 9,312 appear in active docs, require explicit context
            if re.search(r"\b(18,?544|9,?312)\b", ln):
                ctx = " ".join(lines[max(0, idx - 2) : min(len(lines), idx + 1)]).lower()
                if not any(k in ctx for k in ("compute+post", "compute + post", "rerun", "pre-unification", "without input")):
                    violations.append(
                        f"{fp.relative_to(ROOT)}:{idx} -> 18544/9312 must be labeled compute+post only: {ln.strip()}"
                    )

    pptx_path = ROOT / "docs" / "PS4_BitSerial_ZedRush_Final.pptx"
    assert pptx_path.is_file(), "Missing final 7-slide PPTX deck"
    prs = Presentation(str(pptx_path))
    for s_idx, slide in enumerate(prs.slides, 1):
        texts: list[str] = []
        for sh in slide.shapes:
            if sh.has_text_frame:
                texts.append(sh.text_frame.text)
            if sh.has_table:
                for row in sh.table.rows:
                    for cell in row.cells:
                        texts.append(cell.text)
        joined = "\n".join(texts)
        for pat, reason in stale_patterns:
            if re.search(pat, joined):
                violations.append(f"PS4_BitSerial_ZedRush_Final.pptx slide {s_idx} -> {reason}")
        if re.search(r"\b18291\b", joined):
            violations.append(f"PS4_BitSerial_ZedRush_Final.pptx slide {s_idx} -> contains cursor artifact 18291")

    assert not violations, "Number consistency violations found:\n" + "\n".join(violations)


def test_metrics_json_and_rag_kb_index_consistency() -> None:
    metrics = json.loads((ROOT / "judge_rag" / "public" / "data" / "metrics.json").read_text(encoding="utf-8"))
    kb = json.loads((ROOT / "judge_rag" / "kb_index.json").read_text(encoding="utf-8"))

    # Active KB index must not index superseded archive/ or REVIEW 1 PPT/ paths
    bad_paths = [d["path"] for d in kb["docs"] if d["path"].startswith(("archive/", "REVIEW 1 PPT/", "docs/review1/"))]
    assert not bad_paths, f"RAG KB index includes superseded archive paths: {set(bad_paths)}"

    # Pinned facts in kb_index.json must match metrics.json strictly
    pf = kb["pinned_facts"]
    c = metrics["cycles"]
    g = metrics["gates"]
    a = metrics["golden"]["accuracy_pct"]
    for req in (
        str(c["cycles_8b"]),
        str(c["cycles_4b"]),
        str(c["speedup_8b_to_4b"]),
        str(g["wns_ns"]),
        str(g["fmax_mhz"]),
        f"DSP48={g['dsp48_used']}/220",
        str(a["w8a8"]),
        str(a["w4a4"]),
    ):
        assert req in pf, f"kb_index pinned_facts missing {req} from metrics.json:\n{pf}"

    # Headline numbers in START_HERE.md must all belong to allow-list / metrics.json
    allowed = _allowed_number_tokens()
    start_txt = (ROOT / "START_HERE.md").read_text(encoding="utf-8")
    # Strip markdown links/paths/dates/handles first
    clean = re.sub(r"\([^)]+\)", " ", start_txt)
    clean = re.sub(r"2026-\d{2}-\d{2}|\d{2}–\d{2}", " ", clean)
    found_nums = set(re.findall(r"\b\d[\d,]*(?:\.\d+)?\b", clean))
    unknown = [n for n in sorted(found_nums) if n.replace(",", "") not in allowed]
    assert not unknown, f"Unrecognized metric numbers in START_HERE.md not backed by metrics.json/allow-list: {unknown}"
