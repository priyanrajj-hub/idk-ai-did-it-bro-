"""
Build a fast local Retrieval-Augmented Generation (RAG) knowledge index
across all verified PS 4 project documentation, golden reports, Vivado/Yosys
reports, RTL Verilog modules, testbenches, C firmware, and Review 1 artifacts.
Saves: judge_rag/kb_index.json
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_INDEX = Path(__file__).resolve().parent / "kb_index.json"

TARGET_FILES = [
    # Root Judge Entry Guides (00..13) + README / START_HERE
    ("00_START_HERE_JUDGES.md", "Judge Navigation Guide"),
    ("01_PROBLEM_STATEMENT_COMPLIANCE.md", "Problem Statement Compliance & Tick-Mark Sheet"),
    ("02_ARCHITECTURE_AND_5_MODULES.md", "5-Module PL Architecture, Bit-Widths & Cycle Formula"),
    ("03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md", "Inputs, Data Formats, End-to-End Workflow & Outputs"),
    ("04_GOLDEN_MODEL_AND_ACCURACY.md", "Golden Model, Quantization, 26-bit Proof & Accuracy"),
    ("05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md", "Zero DSP48E1 & Zero Hardware Multiplier Proof"),
    ("06_VERIFICATION_AND_WAVEFORMS.md", "Self-Checking Verification, Testbenches & Waveforms"),
    ("07_VIVADO_UTILIZATION_TIMING_POWER.md", "Vivado Utilization, Timing & Power"),
    ("08_BENCHMARKS_AND_MAC_COMPARISON.md", "Benchmarks: 4b vs 8b, OOC PE vs MAC & PL vs ARM"),
    ("09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md", "On-Board ZedBoard Results, Photos & Switch Guide"),
    ("10_LIMITATIONS_AND_HONEST_TRADEOFFS.md", "Honest Limitations, Caveats & Future Work"),
    ("11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md", "Judge Q&A Cheat Sheet & Full-Forms Glossary"),
    ("12_PS_PL_PARTITION_AND_TEAM_PLAN.md", "PS-PL Partition & Team Workstream Split"),
    ("13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md", "Reproducibility & Release Binaries"),
    ("START_HERE.md", "Quick-Start Guide & Repository Map"),
    ("README.md", "Repository Overview & Results Summary"),
    # Kept Docs & Board Evidence
    ("docs/HARDWARE_BRINGUP.md", "ZedBoard Step-by-Step Board Bring-Up & Troubleshooting"),
    ("docs/JUDGE_DEMO_SCRIPT.md", "60-Second Click Path & 3-Minute Live Judge Demo Script"),
    ("docs/QA_CHEATSHEET.md", "Technical Q&A Defense Cheat Sheet"),
    ("docs/ARM_BASELINE_AUDIT.md", "ARM Cortex-A9 -O2 Baseline Fairness Audit"),
    ("docs/board_evidence/README.md", "Physical ZedBoard Photos, UART Captures & Video Proof"),
    # Reports & Benchmark JSONs
    ("reports/FINAL_REPORT.md", "Master Requirement-to-Proof Verification Report"),
    ("reports/BENCHMARKS.md", "Measured Benchmarks (Vivado, Yosys, OOC MAC, N=300 PS vs PL)"),
    ("reports/VITIS_WORKSPACE_TABLE.md", "Vitis 2026.1 All Components, Peripherals & 4-Way Benchmarks Table"),
    ("reports/benchmarks_n300.json", "Canonical N=300 COM14 On-Board Benchmark JSON"),
    ("reports/vitis_components_summary.json", "Compiled Vitis 2026.1 ELF Sections and Roles"),
    ("reports/summary.json", "Vivado Post-Impl Hard Gates, OOC Comparison & Timing Sim Summary"),
    ("reports/imu_validation.json", "128x6 Raw IMU Feature Extractor Validation Against UCI HAR"),
    ("reports/dsp_check.txt", "Vivado & Yosys 0-DSP48 & 0-Latch Proof"),
    ("reports/vivado_metrics.json", "Vivado Post-Impl & OOC PE vs MAC Metrics JSON"),
    ("reports/yosys_synth_summary.json", "Yosys synth_xilinx Resource & DSP Summary"),
    ("reports/sim_results.json", "All 5 Unit + System (2,947x2 Verilator & xsim) Results"),
    ("reports/mod1_sim.log", "Module 1 Icarus Verification Log"),
    # Golden Model & Overview
    ("golden/results.json", "Golden Model Results, Shifts, 26-bit Acc Proof & Cycle Formula"),
    ("tb/vectors/README.md", "Testbench Vectors Format & Bit Widths"),
    # RTL Modules & Constraints
    ("rtl/bit_serial_serializer_bram.v", "Module 1 RTL: AXI-Stream & BRAM Serializer"),
    ("rtl/bit_serial_pe_array.v", "Module 2 RTL: 16-PE MAC-Free Bit-Serial Array"),
    ("rtl/precision_ctrl_fsm.v", "Module 3 RTL: SW0 Dynamic Precision Controller FSM"),
    ("rtl/post_proc_argmax.v", "Module 4 RTL: Bias, ReLU, Arith Shift, Sat & Hardware ArgMax"),
    ("rtl/axi_demo_if.v", "Module 5 RTL: AXI4-Lite Register Block & LEDs"),
    ("rtl/ps4_bitserial_top.v", "Top-Level PL Wrapper (AXIS + AXI4-Lite + SW0 + LEDs)"),
    ("rtl/mac_baseline_ref.v", "Conventional Parallel MAC Baseline RTL (Comparison Only)"),
    ("vivado/xdc/zedboard_ps4.xdc", "Official Digilent ZedBoard Pin Constraints"),
    ("vivado/tcl/build_bd_and_impl.tcl", "Vivado Block Design, Synthesis, Impl & DSP/Timing Gates"),
    # Testbenches & PS C Firmware
    ("tb/tb_mod1_serializer_bram.v", "Module 1 Self-Checking Testbench"),
    ("tb/tb_ps4_system.v", "Full-System Self-Checking Testbench"),
    ("sw/main.c", "Bare-Metal ARM Cortex-A9 DMA/AXI4-Lite Driver, C Baseline & UART Demo"),
    ("sw/uart_capture.py", "UART Live Capture & ARM Speedup Parser"),
    ("sw/deploy_zedboard.py", "ZedBoard JTAG XSDB + SD BOOT.BIN Deployment Script"),
    ("app/server.py", "PS 4 Edge AI Studio End-to-End Web App & Verilator/C/UART Server"),
    ("app/rtl_infer_runner.cpp", "Interactive Verilator RTL Inference Runner"),
]


def _extract_md_title(fp: Path, fallback: str) -> str:
    try:
        for ln in fp.read_text(encoding="utf-8", errors="ignore").splitlines():
            s = ln.strip()
            if s.startswith("#"):
                title = s.lstrip("#").strip()
                if title:
                    return title[:120]
    except OSError:
        pass
    return fallback


def collect_target_files() -> list[tuple[str, str]]:
    """Build deduplicated target list, prioritizing canonical docs/00_..10_*.md and proofs/*.md."""
    seen: set[str] = set()
    entries: list[tuple[str, str]] = []

    def add(rel_path: str, title: str) -> None:
        norm = rel_path.replace("\\", "/")
        if norm in seen or norm.startswith("REVIEW 1 PPT/") or norm.startswith("archive/"):
            return
        seen.add(norm)
        entries.append((norm, title))

    # 1. Root canonical numbered docs (00_START_HERE_JUDGES.md .. 13_*.md)
    for fp in sorted(ROOT.glob("*.md")):
        if re.match(r"^(0[0-9]|1[0-3])_.*\.md$", fp.name):
            add(fp.name, _extract_md_title(fp, fp.stem.replace("_", " ")))

    # 2. Proof notes (proofs/*.md)
    proofs_dir = ROOT / "proofs"
    if proofs_dir.is_dir():
        for fp in sorted(proofs_dir.glob("*.md")):
            rel = f"proofs/{fp.name}"
            fallback = f"Proof: {fp.stem.replace('_', ' ')}"
            add(rel, _extract_md_title(fp, fallback))

    # 3. Remaining explicit project targets (stale REVIEW 1 PPT/ duplicates excluded)
    for rel_path, title in TARGET_FILES:
        add(rel_path, title)

    return entries

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "are", "was",
    "were", "will", "not", "all", "can", "use", "only", "when", "then", "also",
    "have", "has", "each", "both", "one", "per", "via", "using", "our", "your",
}


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9_]+", text.lower())
    return [t for t in toks if len(t) > 1 and t not in STOPWORDS]


def chunk_text(text: str, max_chars: int = 1300, overlap: int = 180) -> list[str]:
    lines = text.splitlines()
    chunks: list[str] = []
    buf: list[str] = []
    buf_len = 0
    for ln in lines:
        if buf_len + len(ln) + 1 > max_chars and buf:
            chunks.append("\n".join(buf))
            # Keep tail lines for overlap
            tail: list[str] = []
            tlen = 0
            for prev in reversed(buf):
                if tlen + len(prev) + 1 > overlap:
                    break
                tail.append(prev)
                tlen += len(prev) + 1
            buf = list(reversed(tail))
            buf_len = sum(len(x) + 1 for x in buf)
        buf.append(ln)
        buf_len += len(ln) + 1
    if buf:
        chunks.append("\n".join(buf))
    return chunks


def build_pinned_facts() -> str:
    metrics_p = ROOT / "reports" / "site_metrics.json"
    if metrics_p.is_file():
        m = json.loads(metrics_p.read_text(encoding="utf-8"))
        c = m.get("cycles", {})
        g = m.get("gates", {})
        a = (m.get("golden") or {}).get("accuracy_pct", {})
        fi = ((m.get("vivado") or {}).get("full_impl") or {})
        yos = (m.get("yosys") or {}).get("ps4_bitserial_top", {})
        hil = m.get("hil", {})
        return (
            "VERIFIED PS 4 SNAPSHOT (sourced directly from reports/site_metrics.json & public/data/metrics.json):\n"
            "- Problem Statement 4: MAC-Free Bit-Serial Neural Computation Engine on Digilent ZedBoard (XC7Z020-CLG484-1) @ 100 MHz PL clock.\n"
            "- Team: PRIYANRAJ J (CCE25020) and MAHADEVAN MS (CCE25004).\n"
            f"- Accuracy (N=2,947): Float32={a.get('float32', 'pending')}%, W8A8={a.get('w8a8', 'pending')}%, W4A4={a.get('w4a4', 'pending')}%.\n"
            f"- Cycles ({c.get('definition', 'AXIS beat 0 -> done_pulse')}): 8b={c.get('cycles_8b', 'pending')} cyc ({c.get('pl_us_8b', 'pending')} us), "
            f"4b={c.get('cycles_4b', 'pending')} cyc ({c.get('pl_us_4b', 'pending')} us), ratio={c.get('speedup_8b_to_4b', 'pending')}x.\n"
            f"- Vivado Post-Impl: DSP48={g.get('dsp48_used', 'pending')}/220, Latches={g.get('latches', 'pending')}, "
            f"WNS={g.get('wns_ns', 'pending')} ns, Fmax={g.get('fmax_mhz', 'pending')} MHz, LUT={((fi.get('util') or {}).get('LUT') or {}).get('used', 'pending')}.\n"
            f"- Yosys standalone top: LUT={yos.get('LUT', 'pending')}, FF={yos.get('FF', 'pending')}, DSP48E1={yos.get('DSP48E1', 'pending')}, Latches={yos.get('LATCH', 'pending')}.\n"
            f"- On-board ZedBoard (N={hil.get('n_samples_verified', 'pending')}, {hil.get('port', 'pending')}): status={hil.get('status', 'pending')}, PL 8b={hil.get('pl_8b_us', 'pending')} us vs ARM {hil.get('arm_8b_us', 'pending')} us ({hil.get('speedup_8b', 'pending')}x); PL 4b={hil.get('pl_4b_us', 'pending')} us vs ARM {hil.get('arm_4b_us', 'pending')} us ({hil.get('speedup_4b', 'pending')}x); DMA+PL 8b={hil.get('dma_pl_8b_us', 'pending')} us / 4b={hil.get('dma_pl_4b_us', 'pending')} us; source={hil.get('tag', 'pending')}."
        )
    res = json.loads((ROOT / "golden" / "results.json").read_text(encoding="utf-8"))
    return f"GOLDEN BASELINE ONLY (hardware summary pending): {json.dumps(res)}"


def main() -> int:
    docs: list[dict] = []
    targets = collect_target_files()
    indexed_files = 0
    for rel_path, title in targets:
        fp = ROOT / rel_path
        if not fp.is_file():
            continue
        indexed_files += 1
        raw = fp.read_text(encoding="utf-8", errors="ignore")
        for idx, ch in enumerate(chunk_text(raw)):
            toks = tokenize(f"{title} {rel_path} {ch}")
            docs.append({
                "id": f"{rel_path}#c{idx}",
                "path": rel_path,
                "title": title,
                "chunk_idx": idx,
                "text": ch,
                "tf": dict(Counter(toks)),
                "len": len(toks),
            })

    n_docs = len(docs)
    df: Counter[str] = Counter()
    for d in docs:
        for t in d["tf"]:
            df[t] += 1
    idf = {t: math.log((n_docs - c + 0.5) / (c + 0.5) + 1.0) for t, c in df.items()}
    avg_dl = sum(d["len"] for d in docs) / max(1, n_docs)

    payload = {
        "pinned_facts": build_pinned_facts(),
        "n_docs": n_docs,
        "avg_dl": avg_dl,
        "idf": idf,
        "docs": docs,
    }
    OUT_INDEX.write_text(json.dumps(payload), encoding="utf-8")
    print(f"Built RAG KB index: {OUT_INDEX} ({n_docs} chunks across {indexed_files} indexed files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
