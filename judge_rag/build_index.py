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
    # Judge Entry Guides (docs/guides/00..13 + START_HERE), Docs Index & Root Governance
    ("docs/guides/00_START_HERE_JUDGES.md", "Judge Navigation Guide"),
    ("docs/guides/01_PROBLEM_STATEMENT_COMPLIANCE.md", "Problem Statement Compliance & Tick-Mark Sheet"),
    ("docs/guides/02_ARCHITECTURE_AND_5_MODULES.md", "5-Module PL Architecture, Bit-Widths & Cycle Formula"),
    ("docs/guides/03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md", "Inputs, Data Formats, End-to-End Workflow & Outputs"),
    ("docs/guides/04_GOLDEN_MODEL_AND_ACCURACY.md", "Golden Model, Quantization, 26-bit Proof & Accuracy"),
    ("docs/guides/05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md", "Zero DSP48E1 & Zero Hardware Multiplier Proof"),
    ("docs/guides/06_VERIFICATION_AND_WAVEFORMS.md", "Self-Checking Verification, Testbenches & Waveforms"),
    ("docs/guides/07_VIVADO_UTILIZATION_TIMING_POWER.md", "Vivado Utilization, Timing & Power"),
    ("docs/guides/08_BENCHMARKS_AND_MAC_COMPARISON.md", "Benchmarks: 4b vs 8b, OOC PE vs MAC & PL vs ARM"),
    ("docs/guides/09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md", "On-Board ZedBoard Results, Photos & Switch Guide"),
    ("docs/guides/10_LIMITATIONS_AND_HONEST_TRADEOFFS.md", "Honest Limitations, Caveats & Future Work"),
    ("docs/guides/11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md", "Judge Q&A Cheat Sheet & Full-Forms Glossary"),
    ("docs/guides/12_PS_PL_PARTITION_AND_TEAM_PLAN.md", "PS-PL Partition & Team Workstream Split"),
    ("docs/guides/13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md", "Reproducibility & Release Binaries"),
    ("docs/guides/START_HERE.md", "Quick-Start Guide & Repository Map"),
    ("docs/README.md", "Documentation Index & Guides Overview"),
    ("README.md", "Repository Overview & Results Summary"),
    ("CONTRIBUTING.md", "Contributing Guide & PR Checklist"),
    ("SECURITY.md", "Security Policy & Secret Hygiene"),
    ("CHANGELOG.md", "Project Changelog & Verified Milestones"),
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
    # RTL Modules, Docs & Constraints
    ("rtl/README.md", "RTL Directory Overview & 5 Core Modules Map"),
    ("rtl/bit_serial_serializer_bram.v", "Module 1 RTL: AXI-Stream & BRAM Serializer"),
    ("rtl/bit_serial_pe_array.v", "Module 2 RTL: 16-PE MAC-Free Bit-Serial Array"),
    ("rtl/precision_ctrl_fsm.v", "Module 3 RTL: SW0 Dynamic Precision Controller FSM"),
    ("rtl/post_proc_argmax.v", "Module 4 RTL: Bias, ReLU, Arith Shift, Sat & Hardware ArgMax"),
    ("rtl/axi_demo_if.v", "Module 5 RTL: AXI4-Lite Register Block & LEDs"),
    ("rtl/ps4_bitserial_top.v", "Top-Level PL Wrapper (AXIS + AXI4-Lite + SW0 + LEDs)"),
    ("rtl/mac_baseline_ref.v", "Conventional Parallel MAC Baseline RTL (Comparison Only)"),
    ("vivado/xdc/zedboard_ps4.xdc", "Official Digilent ZedBoard Pin Constraints"),
    ("vivado/tcl/build_bd_and_impl.tcl", "Vivado Block Design, Synthesis, Impl & DSP/Timing Gates"),
    ("vivado/tcl/compare_mac_vivado.tcl", "Vivado OOC Bit-Serial vs Parallel-MAC Comparison Tcl"),
    ("vivado/tcl/post_impl_timing_sim.tcl", "Vivado Post-Implementation SDF Timing Simulation Tcl"),
    ("vivado/tcl/package_ip.tcl", "Vivado Custom IP Packaging Script"),
    ("vivado/tcl/run_vivado_batch.py", "Batch Runner for Vivado Synthesis/Impl/Reports"),
    ("vivado/tcl/run_yosys_check.py", "Yosys Independent Open-Source Synthesis & 0-DSP Check"),
    ("vivado/tcl/gen_vivado_wave_db.py", "Vivado Waveform DB Export Helper"),
    # Golden Model & Python Reference
    ("golden/README.md", "Golden Model & UCI HAR Dataset Download Guide"),
    ("golden/bitserial_ref.py", "Python Bit-Serial Shift-Add Reference Engine"),
    ("golden/dataset.py", "UCI HAR 561-Feature Dataset Loader"),
    ("golden/train_quantize.py", "MLP QAT Training (561->64->6) & Power-of-Two Shifts"),
    ("golden/run_golden.py", "End-to-End Golden Model Pipeline Runner"),
    ("golden/export_artifacts.py", "Exports .mem/.coe Weight & Vector Artifacts"),
    ("golden/test_golden.py", "Golden Model Pytest Verification Suite"),
    # Testbenches
    ("tb/README.md", "Testbenches Overview & Simulator Commands"),
    ("tb/vectors/README.md", "Testbench Vectors Format & Bit Widths"),
    ("tb/tb_mod1_serializer_bram.v", "Module 1 Self-Checking Testbench"),
    ("tb/tb_mod2_pe_array.v", "Module 2 Self-Checking Testbench (16-PE Shift-Add)"),
    ("tb/tb_mod3_precision_ctrl.v", "Module 3 Self-Checking Testbench (SW0 Latching)"),
    ("tb/tb_mod4_post_proc_argmax.v", "Module 4 Self-Checking Testbench (ReLU/Shift/ArgMax)"),
    ("tb/tb_mod5_axi_demo_if.v", "Module 5 Self-Checking Testbench (AXI4-Lite/LEDs)"),
    ("tb/tb_ps4_system.v", "Full-System Self-Checking Testbench"),
    ("tb/tb_post_impl_timing.v", "Post-Implementation SDF Timing Testbench"),
    ("tb/test_c_baseline.c", "Host C Integer Baseline Cross-Check"),
    ("tb/run_sims.py", "Unified Icarus/Verilator/xsim Testbench Runner"),
    ("tb/verilator_main.cpp", "Verilator Full 2,947x2 C++ Simulation Driver"),
    ("tb/live_test_real_dataset.py", "Real Dataset Streaming Verification Script"),
    # PS C Firmware & Vitis 2026.1 Benchmarks
    ("sw/main.c", "Bare-Metal ARM Cortex-A9 DMA/AXI4-Lite Driver, C Baseline & UART Demo"),
    ("sw/ps_only_bench.c", "Standalone PS-Only ARM Cortex-A9 Benchmark (Vitis)"),
    ("sw/pl_only_bench.c", "Standalone PL-Only Hardware Accelerator Benchmark (Vitis)"),
    ("sw/c_standalone_bench.c", "Standalone C Integer Inference Benchmark (Vitis)"),
    ("sw/conn_periph_bench.c", "ZedBoard Peripherals/DMA/GPIO Connectivity Check (Vitis)"),
    ("sw/all_benchmarks_suite.c", "All-in-One N=300 PS vs PL vs DMA+PL Benchmark Suite"),
    ("sw/ps4_c_infer.h", "Shared Integer C Inference Kernel Header"),
    ("sw/ps4_hw_drivers.h", "Shared AXI-DMA & AXI4-Lite Register Driver Header"),
    ("sw/build_sw.py", "Scripted Vitis Firmware & BOOT.BIN Builder"),
    ("sw/build_vitis_benchmarks.py", "Builds All Standalone Vitis Benchmark Components"),
    ("sw/uart_capture.py", "UART Live Capture & ARM Speedup Parser"),
    ("sw/deploy_zedboard.py", "ZedBoard JTAG XSDB + SD BOOT.BIN Deployment Script"),
    # Tools, Tests & Release
    ("tools/gen_site_data.py", "Single-Source-of-Truth metrics.json & glossary.json Generator"),
    ("tools/gen_final_report.py", "Generates FINAL_REPORT.md, BENCHMARKS.md & proofs/"),
    ("tools/hil_test.py", "Python PySerial Hardware-in-the-Loop Test Script"),
    ("tools/validate_imu_extractor.py", "Validates Software-Side 128x6 Raw IMU Extractor"),
    ("tools/check_links.py", "Markdown Relative Link Checker"),
    ("tests/test_number_consistency.py", "Automated Number Consistency & Stale-Metric Guard"),
    ("tests/test_rag_eval.py", "30-Question Grounded RAG Evaluation & Secret-Guard Tests"),
    ("release/README.md", "Release Binaries Manifest & ZedBoard Load Instructions"),
    # Local Studio & Deployed Vercel RAG Web App
    ("app/server.py", "PS 4 Edge AI Studio Local Web App & Verilator/C/UART Server"),
    ("app/rtl_infer_runner.cpp", "Interactive Verilator RTL Inference Runner"),
    ("app/c_infer_runner.c", "Interactive Host C Inference Runner"),
    ("app/test_end_to_end.py", "Local Studio End-to-End Test"),
    ("judge_rag/README.md", "Vercel Workbench & Grounded RAG Architecture Guide"),
]

SENSITIVE_NAME_RE = re.compile(
    r"(^|/)\.env($|\.)|\.(pem|key|p12|pfx|jks)$|(^|/)(id_rsa|id_ed25519|credentials?|secrets?)",
    re.IGNORECASE,
)

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----[\s\S]*?-----END (?:RSA |EC |DSA |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
    re.compile(r"AQ\.[0-9A-Za-z\-_]{25,}"),
    re.compile(r"sk-(?:proj-|ant-)?[0-9A-Za-z\-_]{25,}"),
    re.compile(r"(?:ghp_|gho_|ghu_|ghs_|github_pat_)[0-9A-Za-z_]{20,}"),
    re.compile(r"vcp_[0-9A-Za-z]{20,}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z\-]{20,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._\-]{20,}"),
    re.compile(r"(?i)\b((?:GEMINI_API_KEY|OPENAI_API_KEY|VERCEL_TOKEN|GITHUB_TOKEN|API_KEY|SECRET_KEY|ACCESS_TOKEN|AUTH_TOKEN|PASSWORD)\s*[:=]\s*['\"]?)[A-Za-z0-9._\-]{12,}"),
]


def is_sensitive_path(rel_path: str) -> bool:
    return bool(SENSITIVE_NAME_RE.search(rel_path.replace("\\", "/")))


def redact_secrets(text: str) -> str:
    out = text
    for rx in SECRET_PATTERNS:
        if rx.groups >= 1:
            out = rx.sub(r"\1[REDACTED_SECRET]", out)
        else:
            out = rx.sub("[REDACTED_SECRET]", out)
    return out


def has_secret_leak(text: str) -> str | None:
    for rx in SECRET_PATTERNS:
        m = rx.search(text)
        if m and "[REDACTED_SECRET]" not in m.group(0):
            return rx.pattern[:32]
    return None


def build_code_locations_map() -> str:
    return (
        "# Code Locations & What Each File Does (ps4-bitserial)\n"
        "Repo: https://github.com/priyanrajj-hub/idk-ai-did-it-bro- | Live: https://ps4-judge-rag.vercel.app\n"
        "Security: No API keys, .env files, tokens, or secrets are indexed or exposed.\n"
        "- `rtl/` (5 PL Verilog modules, 0 DSP48E1): `bit_serial_serializer_bram.v` (M1 AXIS slave, BRAM, LSB-first serializer), `bit_serial_pe_array.v` (M2 16-PE shift-add array, 26b acc, sign-plane subtract, no `*`), `precision_ctrl_fsm.v` (M3 SW0 sync & mode latch), `post_proc_argmax.v` (M4 bias/ReLU/shift/sat/ArgMax), `axi_demo_if.v` (M5 AXI4-Lite 0x00..0x20 & LEDs), `ps4_bitserial_top.v`, `mac_baseline_ref.v`.\n"
        "- `sw/` (ARM Cortex-A9 C & Vitis 2026.1): `main.c` (DMA/AXI4-Lite/UART JSON + ARM `-O2` baseline), `all_benchmarks_suite.c` (N=300 COM14 suite), `ps_only_bench.c`, `pl_only_bench.c`, `c_standalone_bench.c`, `conn_periph_bench.c`, `build_sw.py`, `uart_capture.py`, `deploy_zedboard.py`.\n"
        "- `golden/` (ML & bit-exact Python): `dataset.py` (UCI HAR loader), `train_quantize.py` (561->64->6 QAT), `bitserial_ref.py`, `export_artifacts.py`, `run_golden.py`, `test_golden.py`.\n"
        "- `tb/` (Testbenches): `tb_mod1_serializer_bram.v`..`tb_mod5_axi_demo_if.v`, `tb_ps4_system.v`, `tb_post_impl_timing.v`, `verilator_main.cpp` (2,947x2), `run_sims.py`, `test_c_baseline.c`.\n"
        "- `vivado/`: `tcl/build_bd_and_impl.tcl`, `tcl/compare_mac_vivado.tcl`, `tcl/post_impl_timing_sim.tcl`, `tcl/run_yosys_check.py`, `xdc/zedboard_ps4.xdc`.\n"
        "- `judge_rag/` (Vercel Voice RAG & Workbench): `public/index.html`, `api/ask.mjs`, `api/infer.mjs`, `api/benchmark.mjs`, `api/import_eval.mjs`, `lib/ps4_engine.mjs`, `build_index.py`, `rag_engine.py`. Local studio: `app/server.py`, `app/rtl_infer_runner.cpp`.\n"
        "- `docs/` & CI: `docs/README.md`, `docs/guides/` (`00_START_HERE_JUDGES.md`..`13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`, `START_HERE.md`), `proofs/`, `.github/workflows/ci.yml`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`.\n"
        "- `tools/` & `tests/`: `gen_site_data.py`, `gen_final_report.py`, `hil_test.py`, `validate_imu_extractor.py`, `check_links.py`, `test_number_consistency.py`, `test_rag_eval.py`. Release: `release/BOOT.BIN`, `ps4_system_wrapper.bit`, `.xsa`, `.elf`, `SHA256SUMS.txt`."
    )


def build_benchmarks_catalog() -> str:
    return (
        "# Benchmarks, Datasets & Comparisons Used in PS 4\n"
        "1. Dataset: UCI HAR (Human Activity Recognition) — 6 classes (Walking, Upstairs, Downstairs, Sitting, Standing, Laying), 561 features, 7,352 train / 2,947 test vectors (`golden/results.json`).\n"
        "2. Full-test accuracy benchmark (`N=2,947`): Float32 vs quantized W8A8 & W4A4 (`golden/results.json`, `docs/guides/04_GOLDEN_MODEL_AND_ACCURACY.md`).\n"
        "3. On-board ZedBoard live benchmark (`N=300`, `COM14`, `sw/all_benchmarks_suite.c`, `reports/benchmarks_n300.json`): Just PS (ARM Cortex-A9 `-O2` C) vs Just PL (100 MHz FPGA `CYCLE_CNT`) vs Whole System (PS+AXI-DMA+PL), plus 300/300 golden parity.\n"
        "4. Cycle scaling benchmark (8-bit W8A8 vs 4-bit W4A4): end-to-end (AXIS beat 0 -> done_pulse), compute+post only, pure compute (`docs/guides/02_ARCHITECTURE_AND_5_MODULES.md`, `reports/summary.json`).\n"
        "5. Out-of-Context (OOC) hardware comparison (`vivado/tcl/compare_mac_vivado.tcl`, `rtl/mac_baseline_ref.v`): 16-PE bit-serial vs parallel DSP-MAC vs parallel LUT-MAC at 100 MHz (Vivado vectorless Low-confidence power).\n"
        "6. Verification suites (`tb/run_sims.py`, `reports/sim_results.json`): 5 unit TBs, system TB, Verilator 2,947x2, Vivado xsim, routed SDF timing sim, Yosys `synth_xilinx` 0-DSP check.\n"
        "7. Software-only raw IMU demo validation (`tools/validate_imu_extractor.py`, `reports/imu_validation.json`): 12 real UCI HAR 128x6 windows via 361-feature 0.3 Hz Butterworth pipeline (never wired to ZedBoard)."
    )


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
    """Build deduplicated target list, prioritizing canonical docs/guides/00_..13_*.md and proofs/*.md."""
    seen: set[str] = set()
    entries: list[tuple[str, str]] = []

    def add(rel_path: str, title: str) -> None:
        norm = rel_path.replace("\\", "/")
        if norm in seen or norm.startswith("REVIEW 1 PPT/") or norm.startswith("archive/"):
            return
        seen.add(norm)
        entries.append((norm, title))

    # 1. Canonical numbered judge guides (docs/guides/00_START_HERE_JUDGES.md .. 13_*.md) + START_HERE.md
    guides_dir = ROOT / "docs" / "guides"
    if guides_dir.is_dir():
        for fp in sorted(guides_dir.glob("*.md")):
            if re.match(r"^(0[0-9]|1[0-3])_.*\.md$", fp.name) or fp.name == "START_HERE.md":
                add(f"docs/guides/{fp.name}", _extract_md_title(fp, fp.stem.replace("_", " ")))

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

    def add_chunks(rel_path: str, title: str, raw_text: str) -> None:
        safe_raw = redact_secrets(raw_text)
        # Keep large code files concise to avoid bloating serverless bundle size
        max_chars_file = 45000 if rel_path.endswith((".v", ".c", ".h", ".py", ".cpp", ".mjs", ".tcl", ".xdc")) else 80000
        if len(safe_raw) > max_chars_file:
            safe_raw = safe_raw[:max_chars_file] + "\n... [truncated for index size]"
        for idx, ch in enumerate(chunk_text(safe_raw)):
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

    # Synthesized concise code-location & benchmark catalogs (high-signal single chunks for judge Q&A)
    add_chunks(
        "repo://code_locations_map",
        "Complete Code Locations & Module Functions Map",
        build_code_locations_map(),
    )
    add_chunks(
        "repo://benchmarks_catalog",
        "Benchmarks, Datasets & Comparisons Used",
        build_benchmarks_catalog(),
    )
    indexed_files += 2

    for rel_path, title in targets:
        if is_sensitive_path(rel_path):
            continue
        fp = ROOT / rel_path
        if not fp.is_file():
            continue
        indexed_files += 1
        raw = fp.read_text(encoding="utf-8", errors="ignore")
        add_chunks(rel_path, title, raw)

    n_docs = len(docs)
    df: Counter[str] = Counter()
    for d in docs:
        for t in d["tf"]:
            df[t] += 1
    idf = {t: math.log((n_docs - c + 0.5) / (c + 0.5) + 1.0) for t, c in df.items()}
    avg_dl = sum(d["len"] for d in docs) / max(1, n_docs)

    payload = {
        "pinned_facts": redact_secrets(build_pinned_facts()),
        "n_docs": n_docs,
        "avg_dl": avg_dl,
        "idf": idf,
        "docs": docs,
    }
    serialized = json.dumps(payload)
    leak = has_secret_leak(serialized)
    if leak:
        raise RuntimeError(f"Secret-scan FAILED while building kb_index.json (pattern: {leak})")
    OUT_INDEX.write_text(serialized, encoding="utf-8")
    print(f"Built RAG KB index: {OUT_INDEX} ({n_docs} chunks across {indexed_files} indexed files, {len(serialized):,} B, secret_scan=CLEAN)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
