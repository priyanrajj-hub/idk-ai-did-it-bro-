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
    # Core Plain-English & Engineering Documentation
    ("docs/00_START_HERE.md", "Start Here: One-Page Plain-English Overview"),
    ("docs/01_GLOSSARY_FULL_FORMS.md", "Complete Technical Glossary & Full Forms"),
    ("docs/02_PROBLEM_STATEMENT_CHECKLIST.md", "PDF PS 4 Rules & Review 1/2/3 Compliance Checklist"),
    ("docs/03_ARCHITECTURE.md", "5-Module Architecture, Bit-Widths & Cycle Formula"),
    ("docs/04_HOW_IT_WORKS_SIMPLE.md", "Plain-English Shift-and-Add & 3x11=33 Walkthrough"),
    ("docs/05_PS_PL_PARTITION.md", "ARM PS vs FPGA PL Partition Table"),
    ("docs/06_TEAM_PLAN.md", "Team Ownership & Milestone Timeline"),
    ("docs/07_VERIFICATION.md", "Simulation Verification & Testbenches"),
    ("docs/08_RESULTS_AND_BENCHMARKS.md", "Auto-Generated Benchmark Results from reports/"),
    ("docs/09_JUDGE_QA.md", "20 Judge Questions & Cited Answers"),
    ("docs/10_HARDWARE_BRINGUP.md", "ZedBoard Hardware Bring-Up & 6-Activity Switch Guide"),
    ("docs/CYCLE_COUNT.md", "Cycle Count Reconciliation & Post-Impl Simulation Note"),
    ("docs/PROTOCOL.md", "ZedBoard UART 115200 8N1 @JSON Protocol & Register Map"),
    ("REVIEW 1 PPT/Review1_Checklist_Summary.md", "Review 1 Rubric Checklist"),
    ("REVIEW 1 PPT/Review1_Pitch_and_QA.md", "Review 1 60s Pitch & 8 Judge Q&As"),
    ("docs/ARCHITECTURE.md", "5-Module PL Architecture, Bit-Widths & AXI4-Lite Register Map"),
    ("docs/partition_and_plan.md", "PS-PL Partitioning, Team Split (CCE25020 & CCE25004), Risks & Timeline"),
    ("docs/QA_CHEATSHEET.md", "Technical Q&A Defense Cheat Sheet"),
    ("docs/STATUS.md", "Project Phase Status Tracker"),
    ("docs/PLAN.md", "Hackathon Master Plan"),
    ("docs/WAVEFORM_SCREENSHOT_WORKFLOW.md", "Vivado & GTKWave Waveform Guide"),
    ("README.md", "Repository Overview & Make Targets"),
    # Golden Model & Quantitative Results
    ("golden/results.json", "Golden Model Results, Shifts, 26-bit Acc Proof & Cycle Formula"),
    ("tb/vectors/README.md", "Testbench Vectors Format & Bit Widths"),
    ("reports/FINAL_REPORT.md", "Final Compliance & Automated Gate Verification Report"),
    ("reports/summary.json", "Hard Gates & Vivado Implementation Summary JSON"),
    ("reports/sim/summary.json", "All Unit + System Simulation Summary JSON"),
    ("reports/mac_vs_bitserial.json", "Out-of-Context 16-PE Bit-Serial vs Parallel MAC JSON"),
    ("reports/hil.json", "Hardware-in-the-Loop (HIL) Verification Summary JSON"),
    ("reports/BENCHMARKS.md", "Measured Benchmarks (Vivado, Yosys, OOC MAC, 4b vs 8b)"),
    ("reports/dsp_check.txt", "Vivado & Yosys 0-DSP48 & 0-Latch Proof"),
    ("reports/vivado_metrics.json", "Vivado Post-Impl & OOC PE vs MAC Metrics JSON"),
    ("reports/yosys_synth_summary.json", "Yosys synth_xilinx Resource & DSP Summary"),
    ("reports/sim_results.json", "All 5 Unit + System (2,947x2 Verilator & xsim) Results"),
    ("reports/mod1_sim.log", "Module 1 Icarus Verification Log"),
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
    ("sw/ps4_sw.h", "Shared ZedBoard Base Addresses & Register Definitions"),
    ("sw/main.c", "Bare-Metal ARM Cortex-A9 Main Orchestration & Switch Loop"),
    ("sw/dma.c", "AXI-DMA MM2S Driver & D-Cache Flush"),
    ("sw/regs.c", "AXI4-Lite & AXI-GPIO Register Accessors"),
    ("sw/arm_baseline.c", "Plain ARM Cortex-A9 C Baseline & Global Timer Fix"),
    ("sw/uart_json.c", "ZedBoard UART 115200 8N1 @JSON Command Parser"),
    ("sw/uart_capture.py", "UART Live Capture & ARM Speedup Parser"),
    ("sw/deploy_zedboard.py", "ZedBoard JTAG XSDB + SD BOOT.BIN Deployment Script"),
    ("app/server.py", "PS 4 Edge AI Studio End-to-End Web App & Verilator/C/UART Server"),
    ("app/rtl_infer_runner.cpp", "Interactive Verilator RTL Inference Runner"),
    ("docs/REVIEW2_CHECKLIST.md", "Review 2 & Review 3 Readiness Proof Matrix"),
]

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
    res = json.loads((ROOT / "golden" / "results.json").read_text(encoding="utf-8"))
    viv = json.loads((ROOT / "reports" / "vivado_metrics.json").read_text(encoding="utf-8"))
    yos = json.loads((ROOT / "reports" / "yosys_synth_summary.json").read_text(encoding="utf-8"))
    fi = viv["full_impl"]
    return (
        "VERIFIED PS 4 PROJECT SNAPSHOT (NEVER CONTRADICT THESE EXACT NUMBERS):\n"
        "- Problem Statement 4: MAC-Free Bit-Serial Neural Computation Engine on Digilent ZedBoard (XC7Z020-CLG484-1) @ 100 MHz PL clock.\n"
        "- Team Members: PRIYANRAJ J (CCE25020) and MAHADEVAN MS (CCE25004), 2 members across 3 balanced workstreams.\n"
        "- GitHub Repo: https://github.com/priyanrajj-hub/idk-ai-did-it-bro-\n"
        "- Workload: UCI HAR smartphone activity recognition (561 features -> 64 ReLU -> 6 classes; 7,352 train / 2,947 test).\n"
        f"- Accuracy (N=2,947): Float32 = {res['accuracy_pct']['float32']}%, W8A8 (SW0=1) = {res['accuracy_pct']['w8a8']}%, W4A4 (SW0=0) = {res['accuracy_pct']['w4a4']}%.\n"
        "- Power-of-two quantization only (no hardware multipliers): W8A8 x_shift=7, shifts=(11,7); W4A4 x_shift=3, shifts=(7,3).\n"
        "- Accumulator sizing: worst-case 561*128*128 = 9,191,424 -> fits signed 25b, chosen 26-bit signed ([-33,554,432, +33,554,431]); max observed abs acc1 = 337,081.\n"
        "- Parallelism P=16 PEs: compute cycles = ceil(N_out/16)*N_in*B = 2,308*B. Measured RTL: 8-bit = 18,544 cyc (185.44 us), 4-bit = 9,312 cyc (93.12 us), speedup = 1.991x (~2x).\n"
        "- Simulation: 5/5 Icarus unit TBs PASS (including AXI-Stream stalls & AXI4-Lite skews), Verilator 2,947 x 2 modes PASS (0 mismatches out of 5,894), Vivado xsim 20x2 PASS.\n"
        f"- Vivado 2026.1 Post-Impl (Full SoC w/ PS7+AXI-DMA+GPIO+ps4_core_0): {fi['util']['LUT']['used']}/53,200 LUTs ({fi['util']['LUT']['pct']}%), "
        f"{fi['util']['FF']['used']}/106,400 FFs ({fi['util']['FF']['pct']}%), {fi['util']['BRAM36']['used']}/140 BRAM ({fi['util']['BRAM36']['pct']}%), "
        f"DSP48E1 = {fi['util']['DSP48']['used']}/220 (0.00%), Latches = 0, WNS = +{fi['timing']['wns_ns']} ns (Fmax = {fi['timing']['fmax_mhz']} MHz), "
        f"Total Power = {fi['power']['total_w']} W (Dynamic {fi['power']['dynamic_w']} W).\n"
        f"- Vivado OOC P=16 Comparison: Bit-Serial PE16 = {viv['ooc_bitserial_pe16']['util']['LUT']['used']} LUTs / 0 DSP / 0.007 W dyn vs. "
        f"LUT-MAC = {viv['ooc_mac_lut16']['util']['LUT']['used']} LUTs (2.66x larger) / 0 DSP / 0.021 W dyn (3.00x higher) vs. "
        f"DSP-MAC = {viv['ooc_mac_dsp16']['util']['LUT']['used']} LUTs / 16 DSP / 0.018 W dyn.\n"
        f"- Yosys synth_xilinx standalone top: {yos['ps4_bitserial_top']['LUT']} LUTs, {yos['ps4_bitserial_top']['FF']} FFs, 0 DSP48E1, 0 Latches.\n"
        "- Generated Deliverables: reports/ps4_system_wrapper.bit, reports/ps4_system_wrapper.xsa, sw/build/ps4_demo_app.elf (-O2), sw/build/BOOT.BIN, sw/deploy_zedboard.py, End-to-End Local Studio (app/server.py) & Complete Vercel Platform (judge_rag/).\n"
        "- ONLY Pending Step (Physical Board): Flashing/booting the Digilent ZedBoard in lab via sw/build/BOOT.BIN or python3 sw/deploy_zedboard.py and clicking Connect Physical ZedBoard (WebSerial on Vercel) or running app/server.py / sw/uart_capture.py to log live ARM Cortex-A9 vs. PL on-board timing."
    )


def main() -> int:
    docs: list[dict] = []
    for rel_path, title in TARGET_FILES:
        fp = ROOT / rel_path
        if not fp.is_file():
            continue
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
    print(f"Built RAG KB index: {OUT_INDEX} ({n_docs} chunks across {len(TARGET_FILES)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
