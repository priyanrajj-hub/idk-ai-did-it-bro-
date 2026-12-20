# Problem Statement & Rules Checklist

**What is this file?** This checks every rule from Problem Statement 4 (PS 4) and shows the real status and proof file for each one.

Abbreviations used here: **MAC** (Multiply-ACcumulate), **DSP48E1** (Digital Signal Processing multiplier slice), **PS** (Processing System, ARM CPU), **PL** (Programmable Logic, FPGA hardware), **RTL** (Register-Transfer Level, Verilog code), **TB** (Testbench, simulation test), **WNS** (Worst Negative Slack), **TNS** (Total Negative Slack), **HIL** (Hardware-in-the-Loop, live board test), **OOC** (Out-of-Context single-module build), **LUT** (Look-Up Table), **FF** (Flip-Flop), **BRAM** (Block Random Access Memory), **UCI HAR** (University of California, Irvine Human Activity Recognition dataset), **IMU** (Inertial Measurement Unit).

| # | Requirement / Rule | Status | Measured Result | Proof File |
|---|---|---|---|---|
| 1 | Zero DSP48E1 slices and zero `*` hardware multipliers | **PASS** | Vivado post-impl `0 / 220` DSP48E1 (`0.0%`); Yosys 0.66 `0` DSP48E1; `(* use_dsp = "no" *)` used | `reports/summary.json`, `reports/utilization.rpt`, `reports/yosys_synth_summary.json` |
| 2 | True PS–PL split (all 5 core modules in PL Verilog) | **PASS** | All 5 modules live in `rtl/ps4_bitserial_top.v`; ARM only loads data, drives registers, prints serial UI, and runs C baseline | `docs/05_PS_PL_PARTITION.md`, `rtl/ps4_bitserial_top.v`, `sw/main.c` |
| 3 | Self-checking TBs vs. golden model before bitstream | **PASS** | `5/5` unit TBs + Icarus `20` + XSim `20` + Verilator `2,947 x 2` (`0` mismatches out of `5,894` inferences) | `reports/sim_results.json`, `reports/sim/` |
| 4 | 100 MHz timing closure (`WNS >= 0`, `TNS = 0`, `0` latches) | **PASS** (with OOC caveat) | Full SoC: `WNS +1.413 ns`, `TNS 0.0 ns`, `WHS +0.030 ns`, `Fmax 116.46 MHz`, `0` latches, `0` DRC errors. Caveat: OOC SDF sim has `97 $hold` warnings on `act_hid_mem_reg` (0 X-states at top level) | `reports/timing_summary.rpt`, `reports/drc.rpt`, `reports/methodology.rpt`, `reports/sim/post_impl_timing_sim.log` |
| 5 | Fits on ZedBoard `xc7z020clg484-1` | **PASS** | `2,879 / 53,200` LUT (`5.41%`), `2,701 / 106,400` FF (`2.54%`), `24.5 / 140` BRAM36 (`17.5%`) | `reports/utilization.rpt`, `reports/vivado_impl_util_hier.rpt` |
| 6 | ZedBoard + laptop only (no external hardware sensors) | **PASS** | Uses only ZedBoard pins (`SW0..7`, `BTN[4:0]`, `LD[7:0]`, USB `J14`/`J17`). Browser IMU demo is clearly marked software-side demo input only | `vivado/xdc/zedboard_ps4.xdc`, `reports/imu_validation.json` |
| 7 | `W8A8` accuracy `>= 92%` and `W4A4` reported (`N = 2,947`) | **PASS** | Float32 `94.6725%`, W8A8 `94.8761%` (`2,796/2,947`), W4A4 `95.2155%` (`2,806/2,947`), `0` mismatches | `golden/results.json`, `reports/sim/verilator_2947_full.log` |
| 8 | ~2x speedup when switching 8-bit to 4-bit (`SW0`) | **PASS** | Pure compute `2.000x` (`18,464` vs `9,232`); compute+post `1.991x` (`18,544` vs `9,312`); full stream-to-done `1.935x` (`19,106` vs `9,874`) | `golden/results.json`, `reports/sim_results.json`, `docs/CYCLE_COUNT.md` |
| 9 | Fair area and power comparison vs. parallel MAC | **PASS** (vectorless power) | Vivado OOC 16-PE: Bit-Serial `578` LUT / `0.007 W` dyn vs. LUT-MAC `1,537` LUT (`2.66x`) / `0.021 W` dyn (`3.00x`) vs. DSP-MAC `16` DSP48E1 / `0.018 W` dyn. Full-SoC power is `1.757 W` (`Low` confidence, vectorless) | `reports/summary.json`, `reports/power.rpt` |
| 10 | Live on-board ARM C baseline latency & speedup | **PASS** | `COM14` calibrated HIL (`reports/hil.json`, `50/50` bit-exact, `0` mismatches): PL `191.0`/`98.7 us` vs. ARM `-O2` C `232.7`/`233.0 us` -> **`1.22x` (`8b`) / `2.36x` (`4b`)**; standalone ELFs built in Vitis `2026.1` | `reports/hil.json`, `docs/VITIS_PS_PL_C_BENCHMARKS.md`, `sw/main.c` |
| 11 | Boot & Vitis deliverables (`.bit`, `.xsa`, `.elf`, `BOOT.BIN`) | **DONE** | Prebuilt release binaries tracked in `release/`; Vitis `2026.1` builds `ps_only_bench.elf`, `pl_only_bench.elf`, `ps4_demo_app.elf` & `BOOT.BIN` cleanly | `release/`, `sw/build_sw.py`, `sw/build_vitis_benchmarks.py` |
| 12 | End-to-end website, API (`2,947x2`), IMU & RAG verification | **PASS** | `node judge_rag/test_vercel_local.mjs` (`2,947 x 2` = `0` mismatches), `pytest` (`12/12`), Playwright mobile/desktop UI (`0` errors) | `reports/imu_validation.json`, `judge_rag/public/data/metrics.json` |

## Summary in one sentence
All FPGA design, simulation, synthesis, timing closure, Vitis `2026.1` software builds, live ZedBoard HIL captures (`reports/hil.json`), and bit-exact accuracy rules are **PASS**.
