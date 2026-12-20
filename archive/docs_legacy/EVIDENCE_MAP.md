# Evidence Map: PDF Rules & Rubric Criteria -> Exact Proof Files

Maps every hackathon requirement and Review 1/2/3 rubric line from `Zed_Rush_Problem_Statements.pdf` directly to its verifiable artifact in this repository. Acronyms: **PL** (Programmable Logic), **PS** (Processing System), **DSP48E1** (Digital Signal Processing slice), **WNS** (Worst Negative Slack), **TNS** (Total Negative Slack), **SDF** (Standard Delay Format), **OOC** (Out-of-Context), **HIL** (Hardware-in-the-Loop).

---

## 1. Mandatory Hard Rules (PDF)

| Rule | Exact Proof File(s) | Measured Summary |
|---|---|---|
| **Rule 1:** Zero `DSP48E1` slices, zero hardware multipliers (`*`), `(* use_dsp = "no" *)` | `proofs/01_rule_zero_dsp48_proof.md`, `reports/dsp_check.txt`, `reports/utilization.rpt`, `reports/yosys_synth_summary.json` | Vivado Impl: `0 / 220`; Yosys: `0` |
| **Rule 2:** All 5 core modules run in PL (`rtl/`); ARM PS limited to loading, DMA/AXI4-Lite orchestration, UART demo & C baseline | `proofs/02_rule_ps_pl_5_modules.md`, `rtl/ps4_bitserial_top.v`, `sw/main.c`, `docs/ARCHITECTURE.md` | Verified in `build_bd_and_impl.tcl` |
| **Rule 3:** Self-checking testbenches against Python golden before bitstream | `proofs/03_rule_self_checking_verification.md`, `reports/sim_results.json`, `reports/sim/*.log` | `5/5` unit TBs + `2,947 x 2` Verilator (`0` mismatches) + `xsim_20` |
| **Rule 4:** `100 MHz` PL clock, `WNS >= 0 ns`, `TNS = 0 ns`, no inferred latches, synchronous resets | `proofs/04_rule_100mhz_timing_no_latches.md`, `reports/timing_summary.rpt`, `reports/drc.rpt`, `reports/sim/post_impl_timing_sim.log` | `WNS = +1.413 ns`, `TNS = 0.0 ns`, `0` latches, SDF `0` X-states |
| **Rule 5:** Complete benchmark suite (Util %, Fmax/WNS, PL vs ARM, Bit-Serial vs MAC, 4b vs 8b ~2x) | `proofs/05_rule_benchmarks_and_power.md`, `reports/BENCHMARKS.md`, `reports/summary.json`, `docs/board_evidence/` | OOC `2.66x` LUT / `3.0x` dyn W savings; 4b vs 8b `1.935x` E2E |
| **Rule 6:** ZedBoard + laptop only (no external sensors, cameras, FMC, or second board) | `vivado/xdc/zedboard_ps4.xdc`, `docs/HARDWARE_BRINGUP.md`, `docs/board_evidence/05_zedboard_powered_done_leds_lit.jpg` | Browser IMU isolated as software-only demo input |

---

## 2. Review 1, Review 2 & Review 3 Rubric Traceability

| Review Milestone | Rubric Item | Authoritative Proof Artifact(s) |
|---|---|---|
| **Review 1 (15 Marks)** | 5-module PL architecture & bit widths | `docs/ARCHITECTURE.md`, `docs/block_diagram.png`, `docs/03_ARCHITECTURE.md` |
| **Review 1 (15 Marks)** | Golden UCI HAR model, QAT `W8A8`/`W4A4`, `.mem`/`.coe`, `pytest` | `golden/run_golden.py`, `golden/results.json`, `golden/test_golden.py`, `proofs/07_ps4_golden_and_26b_acc_proof.md` |
| **Review 1 (15 Marks)** | PS–PL partitioning & 2-person / 3-workstream plan | `docs/partition_and_plan.md`, `docs/05_PS_PL_PARTITION.md`, `docs/06_TEAM_PLAN.md` |
| **Review 1 (15 Marks)** | Early bring-up & Module 1 RTL/TB (`TVALID`/`TREADY` stalls) | `rtl/bit_serial_serializer_bram.v`, `tb/tb_mod1_serializer_bram.v`, `reports/mod1_sim.log`, `archive/review1/` |
| **Review 2 (25 Marks)** | All 5 TBs + 2,947x2 parity + 0-DSP fit + Custom IP BD + `BOOT.BIN` | `docs/REVIEW2_CHECKLIST.md`, `proofs/08_review2_rubric_proof.md`, `vivado/tcl/package_ip.tcl`, `release/` |
| **Review 3 (60 Marks)** | Full hardware demo (`SW0`/`SW[7:1]`/`BTNs`/`LD[7:0]`/UART/WebSerial), 7-slide PPT & final proofs | `docs/PS4_BitSerial_ZedRush_Final.pptx`, `reports/FINAL_REPORT.md`, `proofs/09_review3_rubric_and_hil_status.md`, `docs/board_evidence/demo_sw0_live_toggle.mp4` |
