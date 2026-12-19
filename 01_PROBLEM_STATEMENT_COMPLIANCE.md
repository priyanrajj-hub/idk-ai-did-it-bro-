# 01 · Problem Statement Compliance & Judge Tick-Mark Sheet

All requirements below come directly from the official Zed Rush **Problem Statement 4** guide (`Zed_Rush_Problem_Statements.pdf`) and are cross-checked in [`PS4_ZedRush_Final_Report.pdf`](PS4_ZedRush_Final_Report.pdf) (Table XIII) and [`docs/EVIDENCE_MAP.md`](docs/EVIDENCE_MAP.md).

---

## Mandatory Hard Rules

| # | Hard Rule | Status | Exact Measured Result | Proof File(s) |
|---|---|---|---|---|
| 1 | **Zero `DSP48E1` slices & no hardware multipliers** (`*` forbidden on data paths; `(* use_dsp = "no" *)`) | [x] MET | Vivado Impl **`0 / 220` (`0.00%`)**, Yosys **`0`**, zero `*` on RTL data paths | [05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md), [`reports/utilization.rpt`](reports/utilization.rpt), [`reports/dsp_check.txt`](reports/dsp_check.txt) |
| 2 | **All 5 core modules execute in PL**; ARM PS only handles loading, DMA/AXI4-Lite control, demo I/O & C baseline | [x] MET* | All 5 modules synthesized inside `ps4_bitserial_top` (*vectors sent via AXI-DMA; weights currently in BRAM `.mem` init — see [10_LIMITATIONS_AND_HONEST_TRADEOFFS.md](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md)) | [02_ARCHITECTURE_AND_5_MODULES.md](02_ARCHITECTURE_AND_5_MODULES.md), [12_PS_PL_PARTITION_AND_TEAM_PLAN.md](12_PS_PL_PARTITION_AND_TEAM_PLAN.md), [`rtl/ps4_bitserial_top.v`](rtl/ps4_bitserial_top.v) |
| 3 | **Self-checking testbench per module vs. Python golden** before bitstream | [x] MET | `5 / 5` module TBs + `2,947 × 2 = 5,894` Verilator inferences (**`0` mismatches**) + Vivado `xsim_20` PASS | [06_VERIFICATION_AND_WAVEFORMS.md](06_VERIFICATION_AND_WAVEFORMS.md), [`reports/sim_results.json`](reports/sim_results.json), [`reports/sim/`](reports/sim/) |
| 4 | **`100 MHz` PL clock, `WNS >= 0 ns`, `TNS = 0`, no inferred latches, synchronous resets** | [x] MET | **`WNS = +1.413 ns`**, **`TNS = 0.000 ns`**, **`WHS = +0.030 ns`**, **`Fmax = 116.46 MHz`**, **`0` latches**, `0` DRC errors, `0` critical warnings | [07_VIVADO_UTILIZATION_TIMING_POWER.md](07_VIVADO_UTILIZATION_TIMING_POWER.md), [`reports/timing_summary.rpt`](reports/timing_summary.rpt), [`reports/drc.rpt`](reports/drc.rpt) |
| 5 | **Full benchmark suite** (LUT/FF/BRAM/DSP %, Fmax/WNS, PL vs ARM latency, LUT/power vs MAC, 4b vs 8b ~2x) | [x] MET | `19,106` vs `9,874` cyc (**`1.935x`** E2E); OOC LUT-MAC **`2.66x` LUT / `3.0x` dyn W**; calibrated ZedBoard `COM14` ARM `-O2` **`232.7 us` / `233.0 us`** vs PL **`191.0 us` (`1.22x`) / `98.7 us` (`2.36x`)** | [08_BENCHMARKS_AND_MAC_COMPARISON.md](08_BENCHMARKS_AND_MAC_COMPARISON.md), [`reports/BENCHMARKS.md`](reports/BENCHMARKS.md), [`reports/hil.json`](reports/hil.json) |
| 6 | **Platform only: Digilent ZedBoard + laptop** (no external sensors, cameras, FMC, or second board) | [x] MET | Physical demo uses only ZedBoard + USB cables (`J14`/`J17`) + SD `BOOT.BIN`. Browser phone IMU tab is isolated as software-only illustration | [09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md), [`vivado/xdc/zedboard_ps4.xdc`](vivado/xdc/zedboard_ps4.xdc) |

---

## Review 1 / Review 2 / Review 3 Rubric Traceability

| Review | Rubric Criterion | Status | Evidence File |
|---|---|---|---|
| **Review 1** (15 Marks) | 5-module decomposition, block diagram & bit widths | [x] DONE | [02_ARCHITECTURE_AND_5_MODULES.md](02_ARCHITECTURE_AND_5_MODULES.md) |
| **Review 1** (15 Marks) | Golden model, UCI HAR dataset, `.mem`/`.coe`, `pytest` | [x] DONE | [04_GOLDEN_MODEL_AND_ACCURACY.md](04_GOLDEN_MODEL_AND_ACCURACY.md) |
| **Review 1** (15 Marks) | PS–PL partition & team task split | [x] DONE | [12_PS_PL_PARTITION_AND_TEAM_PLAN.md](12_PS_PL_PARTITION_AND_TEAM_PLAN.md) |
| **Review 1** (15 Marks) | Early bring-up + Module 1 RTL/TB | [x] DONE | [`rtl/bit_serial_serializer_bram.v`](rtl/bit_serial_serializer_bram.v), [`archive/review1/`](archive/review1/) |
| **Review 2** (25 Marks) | All 5 module TBs + `2,947 × 2` system parity + 0-DSP fit + Custom IP BD + `BOOT.BIN` | [x] DONE | [06_VERIFICATION_AND_WAVEFORMS.md](06_VERIFICATION_AND_WAVEFORMS.md), [`proofs/08_review2_rubric_proof.md`](proofs/08_review2_rubric_proof.md), [`release/`](release/) |
| **Review 3** (60 Marks) | Live ZedBoard demo (`SW0`, `SW[7:1]`, `BTNs`, `LD[7:0]`, UART `@JSON`, WebSerial), 7-slide PPT & final report | [x] DONE | [09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md), [`docs/PS4_BitSerial_ZedRush_Final.pptx`](docs/PS4_BitSerial_ZedRush_Final.pptx), [`PS4_ZedRush_Final_Report.pdf`](PS4_ZedRush_Final_Report.pdf) |
| **Calibrated HIL Capture** | Re-run calibrated `reports/hil.json` on board after Vitis `xiltimer` 4x clock divider fix + standalone PS/PL/C ELFs | [x] DONE | Calibrated `reports/hil.json` (`COM14`, `50/50` bit-exact, `1.22x` / `2.36x` vs ARM) + Vitis ELFs (`ps_only_bench`, `pl_only_bench`, `ps4_demo_app`) built in [`docs/VITIS_PS_PL_C_BENCHMARKS.md`](docs/VITIS_PS_PL_C_BENCHMARKS.md) |
