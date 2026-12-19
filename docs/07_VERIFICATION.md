# Verification & Test Evidence (Including Honest Caveats)

**What is this file?** This lists every test we ran to prove our design works, and openly reports the warnings and pending checks judges should know about.

Abbreviations used here: **TB** (Testbench), **RTL** (Register-Transfer Level, Verilog code), **AXI4-Stream** (streaming input bus with **TVALID**/**TREADY**/**TLAST**), **AXI4-Lite** (control register bus), **DSP48E1** (hardware multiplier slice), **LUT** (Look-Up Table), **FF** (Flip-Flop), **BRAM** (Block Random Access Memory), **OOC** (Out-of-Context single-module build), **SDF** (Standard Delay Format wire/gate delay file), **WNS** (Worst Negative Slack), **TNS** (Total Negative Slack), **WHS** (Worst Hold Slack), **DRC** (Design Rule Check), **HIL** (Hardware-in-the-Loop, live ZedBoard test), **IMU** (Inertial Measurement Unit), **RMSE** (Root Mean Squared Error).

## 1. Golden Model & Math Checks (`golden/results.json`)
- **Dataset:** UCI HAR (`7,352` train, `2,947` test, `561 -> 64 -> 6` network).
- **Accuracy (`N = 2,947`):** Float32 **`94.6725%`**, W8A8 **`94.8761%`** (`2,796 / 2,947`), W4A4 **`95.2155%`** (`2,806 / 2,947`).
- **Pytest:** `golden/test_golden.py` passes **`4 / 4`** (checked live on this host; see [BASELINE.md](BASELINE.md)).
- **Accumulator proof:** Worst-case 8-bit sum is `561 × 128 × 128 = 9,191,424`. Our 26-bit signed accumulator holds `-33,554,432` to `+33,554,431`. Observed max magnitudes: `337,081` (FC1 8b), `29,462` (FC2 8b), `2,358` (FC1 4b), `95` (FC2 4b).

## 2. RTL Simulation Suite (`reports/sim_results.json` & `reports/sim/`)
All 5 modules have self-checking unit tests plus full-system runs:

| Test | Tool | Result | Exact highlight |
|---|---|---|---|
| `mod1_serializer_bram` | Icarus 12.0 | **PASS** | AXI4-Stream stalls, `TREADY` backpressure, 8b/4b weights & bit-planes |
| `mod2_pe_array` | Icarus 12.0 | **PASS** | 16 PEs, 8b/4b signed & unsigned, `±9.19M` worst case |
| `mod3_precision_ctrl` | Icarus 12.0 | **PASS** | `8b = 19,106` cyc, `4b = 9,874` cyc, `1.935x` ratio |
| `mod4_post_proc_argmax` | Icarus 12.0 | **PASS** | ReLU, shifts, saturation, 20 golden FC2 vectors, tie-break |
| `mod5_axi_demo_if` | Icarus 12.0 | **PASS** | AXI4-Lite skews, `0-DSP` flag, 4b/8b telemetry, LEDs |
| `sys_vcd_1` | Icarus 12.0 | **PASS** | `1/1` in 8b & 4b, saves waveform VCD |
| `sys_iverilog_20` | Icarus 12.0 | **PASS** | `20/20` bit-exact in 8b (`19,106` cyc) & 4b (`9,874` cyc) |
| `xsim_20` | Vivado XSim 2026.1 | **PASS** | `20/20` bit-exact in 8b & 4b |
| `verilator_2947_full` | Verilator | **PASS** | `2,947 × 2 = 5,894` inferences, **`0` mismatches** (`8b: 2,796/2,947`, `4b: 2,806/2,947`) |

*(Also re-run live on this host: `pytest golden` 4/4 PASS, Icarus 7/7 PASS, `test_c_baseline.c` 300/300 PASS, `test_hil_protocol.py` PASS, `test_vercel_local.mjs` `2,947×2` 0-mismatch PASS. See [BASELINE.md](BASELINE.md).)*

## 3. Synthesis & Implementation Checks
- **Vivado 2026.1 Post-Impl (`reports/summary.json`, `utilization.rpt`, `timing_summary.rpt`, `power.rpt`, `drc.rpt`, `methodology.rpt`):**
  - `2,879 / 53,200` LUT (`5.41%`), `2,701 / 106,400` FF (`2.54%`), `24.5 / 140` BRAM36 (`17.5%`), **`0 / 220` DSP48E1 (`0.0%`)**, **`0` latches**.
  - Timing @ 100 MHz: **`WNS +1.413 ns`**, **`TNS 0.0 ns`**, **`WHS +0.030 ns`**, **`Fmax 116.46 MHz`**.
  - Power: `1.757 W` total (`1.610 W` dynamic, `0.147 W` static, `1.539 W` PS7) — **confidence Low (vectorless)**.
  - Critical warnings: `0` synth, `0` impl; DRC errors: `0` (`1` Advisory `REQP-181` inside `axi_dma_0` SDP FIFO); methodology violations: `0`.
- **Yosys 0.66 live check (`reports/yosys_synth_summary.json`):**
  - `ps4_bitserial_top`: `2,112` LUT, `805` FF, `9 RAMB36 + 11 RAMB18`, **`0` DSP48E1**, **`0` latch**.
  - `bit_serial_pe_array`: `818` LUT vs. `mac_baseline_ref FORCE_LUT=1`: `2,994` LUT vs. `FORCE_LUT=0`: `16` DSP48E1.
  - *(Note: an older `reports/dsp_check.txt` snapshot from Yosys 0.71 listed `2,014` LUT / `805` FF / `9 RAMB36 + 11 RAMB18`.)*

## 4. Honest Caveats & Known Issues (Do Not Hide These!)
1. **97 `$hold` warnings in OOC SDF timing sim (`reports/sim/post_impl_timing_sim.log`):**
   The testbench passes with **`29,030` checks, `0` top-level X-states, and `pred=4 @ 19,106 / 9,874` cycles**. However, the log prints **`97` `$hold` violation warnings** on `RAMB18E1.v` inside `act_hid_mem_reg` (`340 ps` vs. `405 ps` limit) in the standalone OOC SDF sim. Full-SoC static timing analysis reports **`WHS = +0.030 ns`**, and switching `act_hid_mem` (`64×8b`) to distributed LUTRAM removes the `RAMB18E1` hold corner (1-line fix on lab PC).
2. **Calibrated physical ZedBoard HIL numbers (`reports/hil.json`, `COM14`):** `50/50` hardware inferences matched golden bit-for-bit (`0` mismatches, `0` DSP48E1): PL = `191.0 us` (`8b`) / `98.7 us` (`4b`), `DMA + PL` = `196.6 us` (`8b`) / `104.3 us` (`4b`), ARM Cortex-A9 `-O2` C (`sw/main.c`) = `232.7 us` (`8b`, **`1.22x`** PL speedup) / `233.0 us` (`4b`, **`2.36x`** PL speedup). Standalone GCC `-O2` C benchmark (`sw/c_standalone_bench.c`, `N=300`) passes `300/300` bit-exact (`12.9502 us` 8b, `10.1975 us` 4b), and Vitis `2026.1` standalone ELFs (`ps_only_bench.elf`, `pl_only_bench.elf`, `ps4_demo_app.elf`) compile cleanly (`docs/VITIS_PS_PL_C_BENCHMARKS.md`).
3. **Release & local build outputs:** Prebuilt binaries live in `release/` (`ps4_system_wrapper.bit`, `ps4_system_wrapper.xsa`, `ps4_demo_app.elf`, `BOOT.BIN`), while `sw/build/` `.elf` / `BOOT.BIN` outputs are excluded by `.gitignore` and regenerate on the lab PC ([RUN_ON_LAB_PC.md](RUN_ON_LAB_PC.md)).
4. **Small RTL comments / edge cases:**
   - `rtl/axi_demo_if.v` comment on line 14 says `CONFIG_META[9:0]` is `10'd16`, while line 203 actually returns live `rx_byte_cnt`.
   - `rtl/axi_demo_if.v` lines 122 & 128 omit `&& !s_axi_awready` / `&& !s_axi_wready` (back-to-back write edge case; safe with single-master polled writes, 1-line fix noted in [09_JUDGE_QA.md](09_JUDGE_QA.md)).
   - `rtl/bit_serial_serializer_bram.v` line 113 has a redundant `s_axis_tlast` check and ignores an early `s_axis_tlast` mid-frame when `rem_after_first >= 4`.
   - `STATUS[4]` (`dsp48_zero_flag`) and `leds[7]` are tied to `1'b1` (not dynamically sensed; real proof is the build gate).
5. **Browser IMU demo (`reports/imu_validation.json`):** Tested on `N = 12` samples (`max_abs_error = 1.44112`, `RMSE = 0.1417`, `mean_pearson_r = 0.9609`, `W8A8 = 83.33%` / `10/12`, `W4A4 = 83.33%` / `10/12`). It is a **software-side demo input only**, not a board sensor.
