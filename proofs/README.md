# Separate Proof Repository Index (`proofs/`)

Generated automatically on `2026-12-19 21:57:15` from measured artifacts (`tools/gen_final_report.py`). Every hackathon rule, PS 4 outcome, and Review 2/3 rubric item has its own standalone proof file:

| Proof File | Covers | Machine Data | Status |
|---|---|---|---|
| [01_rule_zero_dsp48_proof.md](01_rule_zero_dsp48_proof.md) | Hard Rule 1: 0 DSP48E1, zero `*`, `use_dsp="no"`, MAC comparison | `data/01_dsp48_and_ooc_comparison.csv` | **DONE** |
| [02_rule_ps_pl_5_modules.md](02_rule_ps_pl_5_modules.md) | Hard Rule 2: PS vs PL boundary & 5 mandatory PL modules | — | **DONE** |
| [03_rule_self_checking_verification.md](03_rule_self_checking_verification.md) | Hard Rule 3: 5/5 module TBs + Verilator `2947x2` RTL parity + stalls | `data/03_sim_results_table.csv` | **DONE** |
| [04_rule_100mhz_timing_no_latches.md](04_rule_100mhz_timing_no_latches.md) | Hard Rule 4: 100 MHz `WNS >= 0`, `TNS = 0`, `WHS >= 0`, `0` latches, SDF note (`97` `$hold`) | — | **DONE (with note)** |
| [05_rule_benchmarks_and_power.md](05_rule_benchmarks_and_power.md) | Hard Rule 5: Utilization %, Fmax, PL vs ARM, OOC LUT/power vs MAC | `data/05_benchmarks_summary.json` | **DONE / HIL: PENDING-ON-BOARD** |
| [06_ps4_4bit_vs_8bit_speedup_and_accuracy.md](06_ps4_4bit_vs_8bit_speedup_and_accuracy.md) | PS 4 Expected Outcome: `SW0` 4b vs 8b cycles (`19,106` vs `9,874`) & accuracy | — | **DONE** |
| [07_ps4_golden_and_26b_acc_proof.md](07_ps4_golden_and_26b_acc_proof.md) | Power-of-two QAT (`W8A8`/`W4A4`) + 26-bit overflow proof | — | **DONE** |
| [08_review2_rubric_proof.md](08_review2_rubric_proof.md) | Review 2 (25 marks) complete criterion mapping | — | **DONE** |
| [09_review3_rubric_and_hil_status.md](09_review3_rubric_and_hil_status.md) | Review 3 (60 marks) mapping, artifact status, HIL run status | — | **PENDING-ON-BOARD** |
| [10_website_and_imu_validation_proof.md](10_website_and_imu_validation_proof.md) | Single-source `metrics.json`, `/api/infer` `2947` test, WebSerial, IMU extractor error | — | **DONE** |

## Visual Proof Snapshots

| Proof Category | Screenshot / Chart | Evidence Summary |
|---|---|---|
| **Architecture & SoC BD** | ![5-Module PL Architecture](../docs/block_diagram.png) | 5 PL modules + PS DMA/AXI4-Lite boundary (`P=16` PEs, `26b` accumulators) |
| **Vivado IP Integrator** | ![Vivado ps4_system Block Design](../docs/screenshots/15_vivado_block_design_ps4_system.png) | `ps7_0` (`100 MHz`) + `axi_dma_0` + `axi_gpio_0` + `ps4_core_0` |
| **Zero DSP48 & `+1.413 ns` WNS** | ![Vivado Combined DSP 0 and Timing Proof](../docs/screenshots/18_vivado_dsp0_and_timing_combined.png) | `DSPs: 0 / 220 (0.00%)` and `WNS = +1.413 ns`, `TNS = 0.000 ns` |
| **Implemented Timing & Floorplan** | ![Vivado Impl Device Timing](../docs/screenshots/16_vivado_impl_device_timing_1413ns.png) | Placed/routed `XC7Z020` (`5.41%` LUTs, `2.54%` FFs, `WHS = +0.030 ns`) |
| **Hierarchical Power (`1.757 W`)** | ![Vivado Power Summary](../docs/screenshots/19_vivado_power_summary_1757w.png) | `1.539 W` PS7 + `0.071 W` PL dynamic + `0.147 W` static |
| **JTAG Hardware Manager** | ![Vivado Hardware Manager Programmed](../docs/screenshots/20_vivado_hw_manager_programmed.png) | Real `xc7z020_1` board programmed cleanly in Vivado 2026.1 |
| **UCI HAR Accuracy Chart** | ![Bench Accuracy Chart](../docs/charts/bench_accuracy.png) | Float32 `94.67%`, `W8A8` `94.88%`, `W4A4` `95.22%` (`2,947` test vectors) |
| **Vivado `xsim` Mode Transition** | ![Vivado xsim Mode Transition](../docs/waveforms/vivado_xsim_zoom_transition.png) | Cycle-accurate `8b` (`19,106` cyc) -> `4b` (`9,874` cyc) transition |
| **ZedBoard Live Close-Up** | ![ZedBoard Close-Up LEDs](../docs/board_evidence/11_zedboard_closeup_leds_done_power.jpg) | `POWER` + blue `DONE` + `LD7=1` (`0 DSP48`) + status LEDs lit on bench |
| **Live WebSerial (`COM14`)** | ![WebSerial Live COM14](../docs/board_evidence/10_webserial_live_connected_com14.jpg) | Deployed Vercel UI streaming live registers & predictions over `COM14` |
| **Vercel Hologram & Staircase** | ![Vercel Connected Staircase Hologram](../docs/board_evidence/13_vercel_live_zedboard_connected_hologram.png) | Emerald ZedBoard Silicon Lock + `Walking Upstairs` staircase Hologram |
| **Confidence Math & Terminal** | ![Confidence Math and Terminal](../docs/board_evidence/14_vercel_live_confidence_math_terminal.png) | Temperature + Laplace no-`100%` calibration breakdown & `ttyPS0` terminal |

