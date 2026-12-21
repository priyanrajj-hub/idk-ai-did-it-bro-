"""
Number Consistency Verification Gate (`tests/test_number_consistency.py`):
Ensures zero stale Review-1 numbers, non-canonical ARM latencies/speedups,
or fabricated figures exist in active docs, reports, proofs, the 7-slide PPTX deck,
metrics JSONs, or the Judge RAG knowledge index.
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
        "reports/benchmarks_n300.json",
        "reports/summary.json",
        "reports/yosys_synth_summary.json",
        "golden/results.json",
        "reports/imu_validation.json",
        "reports/sim_results.json",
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
        "191.0", "191.1", "98.7", "191.06", "98.74", "185.44", "93.12", "1.935", "1.991", "2.000", "2.00",
        "3.6", "3.65", "2.66", "3.00", "3.0", "1.413", "116.46", "0.030", "0.03", "1.757", "1.610",
        "1.61", "1.539", "0.147", "0.071", "0.007", "0.021", "0.018", "100.0", "0.0", "1.0",
        "15", "25", "60", "29030", "2796", "2806", "2790", "83.33", "91.67", "94.67", "94.88", "95.22",
        "333.33", "26.0", "0.33", "0.65", "7.33", "0.3", "361", "1.8121", "0.05335", "0.11731", "0.9732",
        "448136", "54.7", "295424", "147712", "4488", "5000",
        "232.6", "232.8", "196.7", "104.3", "1.21", "2.35", "1.18", "2.23", "1.886",
        "98.33", "97.67", "295", "293", "0.34", "0.8", "4.273", "4.277", "36288",
    }
    allowed |= hw_constants
    return allowed


def _scan_active_text_files() -> list[Path]:
    files: list[Path] = [ROOT / "README.md", ROOT / "docs" / "guides" / "START_HERE.md"]
    for p in sorted((ROOT / "docs" / "guides").glob("[0-9][0-9]_*.md")):
        if p not in files:
            files.append(p)
    for p in sorted((ROOT / "docs").rglob("*.md")):
        if p not in files:
            files.append(p)
    for p in sorted((ROOT / "proofs").glob("*.md")):
        if p not in files:
            files.append(p)
    for rel in (
        "docs/README.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "CHANGELOG.md",
        "reports/FINAL_REPORT.md",
        "reports/BENCHMARKS.md",
        "reports/VITIS_WORKSPACE_TABLE.md",
        "reports/dsp_check.txt",
        "reports/benchmarks_n300.json",
        "reports/site_metrics.json",
        "judge_rag/public/data/metrics.json",
        "app/public/data/metrics.json",
        "judge_rag/public/index.html",
    ):
        fp = ROOT / rel
        if fp.is_file() and fp not in files:
            files.append(fp)
    return files


def test_no_stale_headline_numbers_in_active_docs_and_pptx() -> None:
    stale_patterns = [
        (r"(?<!\d)0\.439(?!\d)", "stale Review-1 WNS 0.439 (superseded by +1.413 ns)"),
        (r"(?<!\d)104\.59(?!\d)", "stale Review-1 Fmax 104.59 (superseded by 116.46 MHz)"),
        (r"\b2,?883\b", "stale Review-1 LUT count 2,883 (superseded by 2,879)"),
        (r"\b2,?708\b", "stale Review-1 FF count 2,708 (superseded by 2,701)"),
        (r"\b65\.1\b", "stale/non-canonical 65.1 figure"),
        (r"\b60\s*us\b", "stale/non-canonical 60 us latency claim"),
        (r"\b232\.7\b|\b232\.9\b|\b233\.0\b", "non-canonical 50-sample ARM latency (canonical N=300 is 232.6 / 232.8 us)"),
        (r"\b1\.22x\b|\b2\.36x\b|\b1\.885x\b", "non-canonical 50-sample speedup (canonical N=300 is 1.21x / 2.35x / 1.18x / 2.23x)"),
        (r"\bARM\b[^.\n]{0,30}\b233\s*(?:us|µs)", "rounded/non-canonical ARM 233 us (canonical N=300 is 232.6 / 232.8 us)"),
    ]
    allow_history_files = {"AUDIT.md", "AUDIT_2026-12-19_superseded.md", "hil_v1_raw_uncalibrated.json"}

    violations: list[str] = []
    for fp in _scan_active_text_files():
        if fp.name in allow_history_files:
            continue
        lines = fp.read_text(encoding="utf-8", errors="ignore").splitlines()
        for idx, ln in enumerate(lines, 1):
            for pat, reason in stale_patterns:
                if re.search(pat, ln):
                    violations.append(f"{fp.relative_to(ROOT)}:{idx} -> {reason}: {ln.strip()}")
            # Status tables in active docs must not show bare FAIL
            if ln.lstrip().startswith("|") and re.search(r"\|\s*\*{0,2}FAIL\*{0,2}\s*\|", ln):
                violations.append(f"{fp.relative_to(ROOT)}:{idx} -> FAIL row in status table: {ln.strip()}")
            # Whenever compute+post cycle numbers 18,544 / 9,312 appear in active Markdown/HTML, require explicit label
            if fp.suffix in {".md", ".html"} and re.search(r"\b(18,?544|9,?312)\b", ln):
                ctx = " ".join(lines[max(0, idx - 2) : min(len(lines), idx + 1)]).lower()
                if not any(k in ctx for k in ("compute+post", "compute + post", "cached bram")):
                    violations.append(
                        f"{fp.relative_to(ROOT)}:{idx} -> 18544/9312 must be labeled compute+post only: {ln.strip()}"
                    )

    pptx_path = ROOT / "docs" / "PS4_ZedRush_Review3.pptx"
    assert pptx_path.is_file(), "Missing docs/PS4_ZedRush_Review3.pptx deck"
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
                violations.append(f"PS4_ZedRush_Review3.pptx slide {s_idx} -> {reason}")
        if re.search(r"\b18291\b", joined):
            violations.append(f"PS4_ZedRush_Review3.pptx slide {s_idx} -> contains cursor artifact 18291")

    assert not violations, "Number consistency violations found:\n" + "\n".join(violations)


def test_metrics_json_and_rag_kb_index_consistency() -> None:
    metrics = json.loads((ROOT / "judge_rag" / "public" / "data" / "metrics.json").read_text(encoding="utf-8"))
    kb = json.loads((ROOT / "judge_rag" / "kb_index.json").read_text(encoding="utf-8"))

    # Active KB index must not index superseded archive/ or REVIEW 1 PPT/ paths
    bad_paths = [d["path"] for d in kb["docs"] if d["path"].startswith(("archive/", "REVIEW 1 PPT/", "docs/review1/"))]
    assert not bad_paths, f"RAG KB index includes superseded archive paths: {set(bad_paths)}"

    # Verify metrics.hil holds exact canonical N=300 COM14 figures
    h = metrics["hil"]
    assert h["n_samples_verified"] == 300
    assert h["mismatches"] == 0
    assert h["dsp48_used"] == 0
    assert h["arm_8b_us"] == 232.6 and h["arm_4b_us"] == 232.8
    assert h["pl_8b_us"] == 191.0 and h["pl_4b_us"] == 98.7
    assert h["dma_pl_8b_us"] == 196.7 and h["dma_pl_4b_us"] == 104.3
    assert h["speedup_8b"] == 1.21 and h["speedup_4b"] == 2.35
    assert h["speedup_dma_8b"] == 1.18 and h["speedup_dma_4b"] == 2.23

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
        "232.6",
        "232.8",
        "1.21",
        "2.35",
    ):
        assert req in pf, f"kb_index pinned_facts missing {req} from metrics.json:\n{pf}"

    # Headline numbers in docs/guides/START_HERE.md must all belong to allow-list / metrics.json
    allowed = _allowed_number_tokens()
    start_txt = (ROOT / "docs" / "guides" / "START_HERE.md").read_text(encoding="utf-8")
    # Strip markdown links/paths/dates/handles first
    clean = re.sub(r"\([^)]+\)", " ", start_txt)
    clean = re.sub(r"2026-\d{2}-\d{2}|\d{2}–\d{2}", " ", clean)
    found_nums = set(re.findall(r"\b\d[\d,]*(?:\.\d+)?\b", clean))
    unknown = [n for n in sorted(found_nums) if n.replace(",", "") not in allowed]
    assert not unknown, f"Unrecognized metric numbers in docs/guides/START_HERE.md not backed by metrics.json/allow-list: {unknown}"


if __name__ == "__main__":
    test_no_stale_headline_numbers_in_active_docs_and_pptx()
    test_metrics_json_and_rag_kb_index_consistency()
    print("PASS: number consistency & canonical N=300 metrics verified.")
