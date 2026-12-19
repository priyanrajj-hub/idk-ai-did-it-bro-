# PS 4: MAC-Free Bit-Serial Neural Computation Engine (Digilent ZedBoard)

> **LIVE VERCEL DASHBOARD (WebSerial + Judge Q&A RAG):** https://ps4-judge-rag.vercel.app  
> **FULL 17-PAGE IEEE-STYLE REPORT:** [PS4_ZedRush_Final_Report.pdf](PS4_ZedRush_Final_Report.pdf) · **7-SLIDE PPTX:** [docs/PS4_BitSerial_ZedRush_Final.pptx](docs/PS4_BitSerial_ZedRush_Final.pptx) · **LIVE `SW0` VIDEO:** [docs/board_evidence/demo_sw0_live_toggle.mp4](docs/board_evidence/demo_sw0_live_toggle.mp4)  
> **Team *"IDK AI DID IT BRO"*:** **PRIYANRAJ J** (`CCE25020`), **MAHADEVAN MS** (`CCE25004`) — Zed Rush (DREAM, Amrita Chennai, 19–20 Dec 2026)  
> **Target:** Digilent ZedBoard (`Zynq-7000 XC7Z020-CLG484-1`) @ **`100 MHz` PL** · **UCI HAR `561 → 64 (ReLU) → 6`**

---

## Judge Instant File Guide (Click Any Heading Directly on GitHub)

Every rubric requirement and judge question is placed as its own **clearly named top-level file** right in the repository root:

| # | Judge Asks… | Click This File | Verified Headline Result |
|---|---|---|---|
| **00** | *Where do I start?* | **[00_START_HERE_JUDGES.md](00_START_HERE_JUDGES.md)** | Full index + single-source report pointers |
| **01** | *Did you follow every PDF rule & rubric?* | **[01_PROBLEM_STATEMENT_COMPLIANCE.md](01_PROBLEM_STATEMENT_COMPLIANCE.md)** | `[x]` All 6 hard rules + Reviews 1–3 mapped |
| **02** | *Show me the 5-module architecture* | **[02_ARCHITECTURE_AND_5_MODULES.md](02_ARCHITECTURE_AND_5_MODULES.md)** | Block diagram PNG, M1–M5 table, bit-widths, cycle formula |
| **03** | *Where do inputs come from & what is transferred?* | **[03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md](03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md)** | `561 B` → `564 B` (`141 × 32b`) DMA → PL → LEDs + `@JSON` |
| **04** | *Show me the ML model, quantization & accuracy* | **[04_GOLDEN_MODEL_AND_ACCURACY.md](04_GOLDEN_MODEL_AND_ACCURACY.md)** | Float `94.67%`, **W8A8 `94.88%`**, **W4A4 `95.22%`**, 26b proof |
| **05** | *Prove zero DSP48E1 & zero multipliers* | **[05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md)** | **`0 / 220` DSP48E1** (Vivado Impl), **`0`** (Yosys), zero `*` |
| **06** | *Show me testbenches & waveforms* | **[06_VERIFICATION_AND_WAVEFORMS.md](06_VERIFICATION_AND_WAVEFORMS.md)** | 5 unit TBs + **`2,947 × 2`** Verilator (**`0` mismatches**) + PNGs |
| **07** | *Show me Vivado utilization, timing & power* | **[07_VIVADO_UTILIZATION_TIMING_POWER.md](07_VIVADO_UTILIZATION_TIMING_POWER.md)** | `2,879` LUT (`5.41%`), `24.5` BRAM (`17.5%`), **`WNS +1.413 ns`** |
| **08** | *Show me benchmarks & MAC comparison* | **[08_BENCHMARKS_AND_MAC_COMPARISON.md](08_BENCHMARKS_AND_MAC_COMPARISON.md)** | **`19,106` vs `9,874` cyc (`1.935x`)**; **`2.66x` LUT / `3.0x` dyn W** vs MAC |
| **09** | *Show me live ZedBoard proof & switch codes* | **[09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md)** | Photos, `COM14` UART logs, video, exact `SW[7:1]` table for all 6 classes |
| **10** | *What are the honest limitations?* | **[10_LIMITATIONS_AND_HONEST_TRADEOFFS.md](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md)** | ARM `~60 us` vs 16-PE PL; `1.935x` vs `2x`; `v2-upgrade` branch |
| **11** | *Q&A cheat sheet & full forms (glossary)* | **[11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md](11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md)** | 10 crisp answers + every abbreviation expanded |
| **12** | *PS vs PL partition & team plan* | **[12_PS_PL_PARTITION_AND_TEAM_PLAN.md](12_PS_PL_PARTITION_AND_TEAM_PLAN.md)** | ARM vs FPGA boundary + Priyanraj J & Mahadevan MS split |
| **13** | *How to reproduce & flash `BOOT.BIN`* | **[13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md](13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md)** | `release/` binaries + SHA-256 + `make` commands |

---

## Verified Headline Scorecard (`reports/summary.json` & `golden/results.json`)

| Metric | Verified Result | Source |
|---|---|---|
| **DSP48E1 Slices** | **`0 / 220` (`0.00%`)** | [`reports/utilization.rpt`](reports/utilization.rpt), [`reports/yosys_synth_summary.json`](reports/yosys_synth_summary.json) |
| **Inferred Latches / DRC Errors / Crit Warnings** | **`0 / 0 / 0`** | [`reports/utilization.rpt`](reports/utilization.rpt), [`reports/drc.rpt`](reports/drc.rpt) |
| **Timing @ `100 MHz` PL** | **`WNS = +1.413 ns` · `TNS = 0.000 ns` · `WHS = +0.030 ns` · `Fmax = 116.46 MHz`** | [`reports/timing_summary.rpt`](reports/timing_summary.rpt) |
| **Full SoC Utilization** | **`2,879` LUT (`5.41%`) · `2,701` FF (`2.54%`) · `24.5` BRAM36 (`17.5%`)** | [`reports/utilization.rpt`](reports/utilization.rpt) |
| **End-to-End Cycles (`first AXIS beat → done_pulse`)** | **`19,106` (`8-bit`, `191.06 us`) · `9,874` (`4-bit`, `98.74 us`) · `1.935x` speedup** *(compute+post only: `18,544`/`9,312`, `1.991x`)* | [`golden/results.json`](golden/results.json), [`reports/sim_results.json`](reports/sim_results.json) |
| **Bit-Exact Verification** | **`5 / 5` unit TBs + `2,947 × 2 = 5,894` Verilator (`0` mismatches) + `xsim_20` + SDF (`0` X-states)** | [`reports/sim_results.json`](reports/sim_results.json), [`reports/sim/`](reports/sim/) |
| **UCI HAR Test Accuracy (`N = 2,947`)** | **Float32 `94.67%` · `W8A8` `94.88%` · `W4A4` `95.22%`** | [`golden/results.json`](golden/results.json) |
| **OOC 16-PE vs. Parallel LUT-MAC** | **`578` vs `1,537` LUT (`2.66x` fewer) · `0.007 W` vs `0.021 W` dyn (`3.0x` lower)** | [`reports/summary.json`](reports/summary.json) |
| **On-Board Power (Vivado Est.)** | **`1.757 W` total** (`PS7 = 1.539 W`, `Static = 0.147 W`, `PL dyn = 0.071 W`) | [`reports/power.rpt`](reports/power.rpt) |
| **Physical ZedBoard Status** | All 6 classes verified on `COM14` + live `SW0` video captured · calibrated `reports/hil.json` re-capture pending after `PS4_GTIMER_HZ` fix | [`docs/board_evidence/`](docs/board_evidence/), [`release/`](release/) |

---

## Two Complementary Web Apps (`app/` vs. `judge_rag/`)

- **`app/`** — **Local Verilator RTL + `-O2` C Studio** (`python app/server.py --port 8080`): compiles and runs real Verilator C++ Verilog simulation, native C baseline, Python golden, and local `pyserial` USB-UART on a workstation.
- **`judge_rag/`** — **Deployed Vercel Serverless Workbench** (https://ps4-judge-rag.vercel.app): runs the bit-exact JavaScript engine (`/api/infer`), connects directly to the ZedBoard over Chrome/Edge **WebSerial**, and answers judge questions with file citations (`/api/ask`).

*(In-progress next-generation branch **`v2-upgrade`** explores `PE_COUNT=64`, 4-byte/clk AXIS ingest, and dynamic AXI-DMA weight loading with IEEE CRC-32; `main` intentionally remains locked to the verified `v1` board-proven design matching [`PS4_ZedRush_Final_Report.pdf`](PS4_ZedRush_Final_Report.pdf).)*

---

## One-Command Targets (`Makefile`) & Folder Map

```bash
pip install -r requirements.txt    # Pinned dependencies (docs/ENVIRONMENT.md)
make golden        # UCI HAR download, float/QAT W8A8/W4A4, 2,947-vec bit-exact pytest
make sim           # 5 unit TBs + Icarus + Verilator 2,947x2 + Vivado xsim
make synth         # Yosys synth_xilinx DSP=0 & latch=0 check
make impl          # Vivado 2026.1 BD + impl + hard gates + OOC MAC + SDF timing sim
make fw            # Vitis 2026.1 ARM Cortex-A9 -O2 ELF + SD-card BOOT.BIN
make site-data     # Validate 128x6->561 IMU extractor & generate public/data/metrics.json
make test-site     # Studio pytest + Vercel /api/infer 2,947x2 + Chromium Playwright
make report        # Generate FINAL_REPORT.md, BENCHMARKS.md & proofs/
make hil           # Run live ZedBoard J14 UART HIL test -> reports/hil.json
```

See **[13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md](13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md)** for the complete directory map and SHA-256 checksums for [`release/`](release/). Older Review 1 snapshots live in [`archive/review1/`](archive/review1/).
