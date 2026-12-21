# 00 · Start Here — Judge Navigation Guide

![DSP48E1 Zero](https://img.shields.io/badge/DSP48E1-0%20%2F%20220-10b981?style=flat-square) ![Timing WNS](https://img.shields.io/badge/WNS-%2B1.413%20ns%20%40%20100%20MHz-10b981?style=flat-square) ![Verilator Parity](https://img.shields.io/badge/2%2C947x2%20Parity-0%20Mismatches-10b981?style=flat-square) ![Accuracy](https://img.shields.io/badge/W8A8%2094.88%25%20%7C%20W4A4%2095.22%25-0ea5e9?style=flat-square)

**Project:** Problem Statement 4 — **MAC-Free Bit-Serial Neural Computation Engine**  
**Platform:** Digilent ZedBoard (`Zynq-7000 XC7Z020-CLG484-1`, `100 MHz` PL clock)  
**Team:** **PRIYANRAJ J** (`CCE25020`), **MAHADEVAN MS** (`CCE25004`) — Team *"IDK AI DID IT BRO"*  
**Hackathon:** Zed Rush 24-Hour FPGA Hackathon (`DREAM`, Amrita Vishwa Vidyapeetham, Chennai — 19–20 Dec 2026)  
**Live Dashboard (Vercel):** https://ps4-judge-rag.vercel.app  
**Full IEEE-Style Paper:** [reports/PS4_ZedRush_Final_Report.pdf](../../reports/PS4_ZedRush_Final_Report.pdf)  
**Final 7-Slide Presentation:** [docs/PS4_ZedRush_Review3.pptx](../PS4_ZedRush_Review3.pptx)

| Physical ZedBoard (`POWER` + Blue `DONE` + `LD[7:0]`) | Live Vercel Hologram & ZedBoard PL Lock |
| :---: | :---: |
| ![ZedBoard Live Hardware Close-Up](../board_evidence/11_zedboard_closeup_leds_done_power.jpg) | ![Live Vercel Connected ZedBoard Hologram](../board_evidence/13_vercel_live_zedboard_connected_hologram.png) |

> **Click any guide below inside `docs/guides/` to inspect proof for every rubric item:**

| Judge Question | Open This Guide | Key Verified Result |
|---|---|---|
| Does it meet **every PDF rule & rubric item**? | [01_PROBLEM_STATEMENT_COMPLIANCE.md](01_PROBLEM_STATEMENT_COMPLIANCE.md) | All 6 hard rules & Reviews 1–3 mapped to evidence files |
| Show me the **5-module architecture & block diagram** | [02_ARCHITECTURE_AND_5_MODULES.md](02_ARCHITECTURE_AND_5_MODULES.md) | Block diagram PNG, M1–M5 table, bit-widths, cycle formula |
| What are the **inputs, data formats, workflow & outputs**? | [03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md](03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md) | DDR3 → AXI-DMA → PL → LEDs + AXI4-Lite + UART `@JSON` |
| Show me the **ML model, quantization & accuracy** | [04_GOLDEN_MODEL_AND_ACCURACY.md](04_GOLDEN_MODEL_AND_ACCURACY.md) | UCI HAR `561→64→6`: Float `94.67%`, W8A8 `94.88%`, W4A4 `95.22%` |
| Prove **0 DSP48E1 slices & zero hardware multipliers** | [05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md) | Vivado Impl **`0 / 220` DSP48E1**, Yosys **`0`**, zero `*` in RTL |
| Show me **self-checking testbenches & waveforms** | [06_VERIFICATION_AND_WAVEFORMS.md](06_VERIFICATION_AND_WAVEFORMS.md) | 5 unit TBs + **`2,947 × 2 = 5,894`** Verilator (**`0` mismatches**) |
| Show me **Vivado utilization, timing & power** | [07_VIVADO_UTILIZATION_TIMING_POWER.md](07_VIVADO_UTILIZATION_TIMING_POWER.md) | `2,879` LUT (`5.41%`), `24.5` BRAM (`17.5%`), **`WNS +1.413 ns`**, `0` latches |
| Show me **benchmarks, 4b vs 8b & MAC comparison** | [08_BENCHMARKS_AND_MAC_COMPARISON.md](08_BENCHMARKS_AND_MAC_COMPARISON.md) | `19,106` vs `9,874` cyc (`1.935x`); `2.66x` LUT / `3.0x` dyn W vs MAC |
| Show me **physical ZedBoard proof & how to flip switches** | [09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | Photos, UART screenshots, live `SW0` video, all 6 class switch codes |
| What are the **honest limitations & future work**? | [10_LIMITATIONS_AND_HONEST_TRADEOFFS.md](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md) | `COM14` (`N=300`): ARM `-O2` `232.6/232.8 us` vs PL `191.0/98.7 us` (**`1.21x` / `2.35x`**); `1.935x` 8b->4b |
| **Standalone Vitis PS, PL & C Benchmarks** | [reports/VITIS_WORKSPACE_TABLE.md](../../reports/VITIS_WORKSPACE_TABLE.md) | Pure C (`sw/c_standalone_bench.c`), PS (`ps_only_bench.elf`), PL (`pl_only_bench.elf`) |
| **Q&A defense cheat sheet & glossary (full forms)** | [11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md](11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md) | Fast answers to judge questions + every acronym expanded |
| Clear **PS vs PL split & team task plan** | [12_PS_PL_PARTITION_AND_TEAM_PLAN.md](12_PS_PL_PARTITION_AND_TEAM_PLAN.md) | Exact ARM vs FPGA boundary + Priyanraj J & Mahadevan MS split |
| **Reproduce everything & download release files** | [13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md](13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md) | `BOOT.BIN`, `.bit`, `.xsa`, `.elf`, `SHA256SUMS.txt`, `make` commands |

---

## Single Source of Truth (Every Number Verified)

Every number across these files comes directly from generated machine-readable reports:
- [`reports/summary.json`](../../reports/summary.json) (Vivado 2026.1 post-implementation utilization, timing, power, OOC MAC comparison, SDF timing simulation)
- [`golden/results.json`](../../golden/results.json) (UCI HAR accuracy, shifts, 26-bit accumulator bounds, cycle formula)
- [`reports/sim_results.json`](../../reports/sim_results.json) (5 unit TBs + Icarus + Verilator `2,947 × 2` + Vivado `xsim`)
- [`reports/yosys_synth_summary.json`](../../reports/yosys_synth_summary.json) (independent open-source Yosys `synth_xilinx` check)
- [`docs/board_evidence/`](../board_evidence/) (physical ZedBoard photos, UART logs, live `SW0` MP4 video, raw v1 HIL capture)
