# Judge Q&A (20 Likely Questions, Crisp 2-Sentence Answers)

**What is this file?** Ready-to-speak answers to 20 likely judge questions in simple English, each citing exact proof files in this repo.

Abbreviations used here: **MAC** (Multiply-ACcumulate), **DSP48E1** (hardware multiplier slice), **LUT** (Look-Up Table), **FF** (Flip-Flop), **BRAM** (Block Random Access Memory), **PS** (Processing System, ARM CPU), **PL** (Programmable Logic, FPGA hardware), **OOC** (Out-of-Context single-module build), **SDF** (Standard Delay Format timing file), **WNS** (Worst Negative Slack), **WHS** (Worst Hold Slack), **Fmax** (Maximum Clock Frequency), **QAT** (Quantization-Aware Training), **STE** (Straight-Through Estimator), **ReLU** (Rectified Linear Unit), **ArgMax** (pick largest score), **DMA** (Direct Memory Access), **HIL** (Hardware-in-the-Loop, real ZedBoard test), **IMU** (Inertial Measurement Unit), **RMSE** (Root Mean Squared Error).

1. **What problem does your project solve?**
   We run 6-class Human Activity Recognition (`561 -> 64 -> 6` UCI HAR network) on a Digilent ZedBoard FPGA with zero hardware multipliers (`0 / 220` DSP48E1 slices). Flipping slide switch `SW0` switches live between accurate 8-bit (`94.88%`) and fast 4-bit (`95.22%`, `1.935x` faster end-to-end) inference (`golden/results.json`, `reports/summary.json`).

2. **How do you multiply numbers without any `*` operator or DSP48E1?**
   We feed each input activation one bit at a time from least significant bit to most significant bit, shifting the weight left by the bit index and adding it (or subtracting on the top sign bit for signed FC1 inputs). Because each shift is just wiring and each step is a 26-bit add/subtract, `rtl/bit_serial_pe_array.v` contains zero `*` operators and uses `(* use_dsp = "no" *)`.

3. **How do you prove Vivado never snuck in a DSP48E1 slice?**
   Both Vivado 2026.1 post-implementation and Yosys 0.66 run automated build checks that fail if DSP48E1 count is not zero. Saved reports prove `0 / 220` DSP48E1 slices in Vivado (`reports/utilization.rpt`, `reports/summary.json`) and `0` in Yosys (`reports/yosys_synth_summary.json`).

4. **How much smaller and lower-power is bit-serial compared to parallel MACs?**
   In Vivado out-of-context 16-PE builds, our bit-serial array uses `578` LUTs and `0.007 W` dynamic power, while a LUT-MAC baseline uses `1,537` LUTs (`2.66x`) and `0.021 W` dynamic power (`3.00x`). A DSP-MAC baseline needs `16` forbidden DSP48E1 slices and `0.018 W` dynamic power (`reports/summary.json`).

5. **Wait — what about the full-system power number (`1.757 W`)?**
   The full-system estimate is `1.757 W` total (`1.610 W` dynamic, `0.147 W` static), and `1.539 W` of that comes from the ARM PS7 block itself rather than our accelerator logic. We also honestly note Vivado's confidence level is **Low** because it is a vectorless estimate with no activity file (`reports/power.rpt`).

6. **Why does 4-bit mode (`SW0 = 0`) run nearly twice as fast as 8-bit mode (`SW0 = 1`)?**
   Our compute loop runs `2,308 × B` cycles where `B` is the bit-width, so cutting `B` from `8` to `4` cuts pure compute from `18,464` to `9,232` cycles (`2.000x`). Including the shared 562-cycle AXI4-Stream load and 80 cycles of prefetch/post-processing gives `19,106` vs. `9,874` cycles (`1.935x` end-to-end; `18,544` vs. `9,312` = `1.991x` on cached rerun, `golden/results.json`).

7. **Why did you see `18,291` cycles in an older Vivado screenshot?**
   In `rtl/precision_ctrl_fsm.v`, `cycle_count` counts up live while `busy` is high and freezes on `done_pulse`. The `18,291` value was simply a waveform cursor placed mid-inference before `done_pulse` finished (explained in `docs/CYCLE_COUNT.md` and `docs/AUDIT.md`).

8. **Why is 4-bit accuracy (`95.22%`) slightly higher than 8-bit (`94.88%`) and float32 (`94.67%`)?**
   We trained each precision with Quantization-Aware Training (QAT) using straight-through estimators constrained to power-of-two shifts, which acted like gentle regularization on the normalized UCI HAR dataset (`N = 2,947`). Both modes beat the `92%` target with `0` mismatches against Verilator RTL (`golden/results.json`, `reports/sim/verilator_2947_full.log`).

9. **Why did you use power-of-two shifts instead of normal scaling factors?**
   General scaling (`M * acc / 2^n`) needs a hardware multiplier, which breaks the zero-multiplier rule. Power-of-two scales turn requantization into a free arithmetic right shift (`>>>`) in `rtl/post_proc_argmax.v` (`shift1=11, shift2=7` in 8b; `shift1=7, shift2=3` in 4b, `golden/results.json`).

10. **Can your 26-bit accumulator ever overflow?**
    The absolute worst-case 8-bit FC1 sum is `561 × 128 × 128 = 9,191,424`, while a 26-bit signed register holds `-33,554,432` to `+33,554,431` (over `3.6x` headroom). On real UCI HAR test samples, the largest observed magnitude was only `337,081` (`golden/results.json`).

11. **How do you handle negative inputs in FC1 vs. unsigned activations in FC2?**
    FC1 inputs are signed two's complement, so `sign_plane` tells `rtl/bit_serial_pe_array.v` to subtract `w << (B-1)` on the top bit-plane. FC2 inputs come right after ReLU so they are always `>= 0`, meaning `sign_plane` stays `0` and all `B` bit-planes add (`tb/tb_mod2_pe_array.v`).

12. **What actually runs on the ARM CPU vs. the FPGA fabric (and did we use Vitis)?**
    All 5 core modules — serializer/BRAM, 16-PE array, precision FSM, post-proc/ArgMax, and AXI4-Lite/LEDs — execute inside PL Verilog (`rtl/ps4_bitserial_top.v`). Using **AMD Vitis 2026.1** (`sw/build_sw.py`, `sw/build_vitis_benchmarks.py`), the ARM PS code lives in `sw/main.c` (`ps4_demo_app.elf` / `BOOT.BIN`), plus standalone `sw/ps_only_bench.c` (`ps_only_bench.elf`) and `sw/pl_only_bench.c` (`pl_only_bench.elf`) compiled at `-O2` using AXI-DMA `MM2S`, AXI4-Lite (`0x4000_0000`), Cortex-A9 Global Timer, and UART JSON (`docs/05_PS_PL_PARTITION.md`, `docs/VITIS_PS_PL_C_BENCHMARKS.md`).

13. **How do you prove the hardware matches software bit-for-bit?**
    We ran 5 self-checking unit testbenches, 20-sample Icarus and Vivado XSim runs, and a full Verilator simulation of all `2,947` test samples in both `8-bit` and `4-bit` modes (`5,894` inferences total). Every single prediction matched the Python golden model with `0` mismatches (`reports/sim_results.json`, `reports/sim/verilator_2947_full.log`).

14. **Did it close timing at 100 MHz on the ZedBoard chip?**
    Yes — Vivado 2026.1 post-implementation reports `WNS = +1.413 ns`, `TNS = 0.0 ns`, `WHS = +0.030 ns`, and `Fmax = 116.46 MHz` on `xc7z020clg484-1` with `0` latches and `0` DRC errors (`reports/timing_summary.rpt`, `reports/drc.rpt`, `reports/methodology.rpt`). Full-SoC size is `2,879 / 53,200` LUTs (`5.41%`), `2,701 / 106,400` FFs (`2.54%`), and `24.5 / 140` BRAM36 (`17.5%`).

15. **Wait — were there any warnings in your post-implementation timing simulation?**
    Yes, we report it openly: `reports/sim/post_impl_timing_sim.log` passes all `29,030` checks with `0` top-level X-states (`pred=4 @ 19,106 / 9,874`), but logs `97 $hold` warnings on `RAMB18E1.v` in `act_hid_mem_reg` (`340 ps` vs. `405 ps` limit) in the OOC SDF sim. One-line lab-PC fix: change `rtl/bit_serial_serializer_bram.v` line 58 from `ram_style = "block"` to `ram_style = "distributed"` so that tiny 64-byte hidden buffer uses LUTRAM instead of a `RAMB18E1` block.

16. **Have you measured the real ARM vs. PL speedup on the physical ZedBoard yet?**
    Yes — calibrated on the physical ZedBoard (`COM14`, `reports/hil.json`, `50/50` bit-exact vectors, `0` mismatches, `0` DSP48E1): ARM Cortex-A9 `-O2` C takes **`232.7 us`** (`8b`) / **`233.0 us`** (`4b`), while pure PL runs in **`191.0 us`** (`8b`, **`1.22x`** speedup) and **`98.7 us`** (`4b`, **`2.36x`** speedup), and end-to-end `DMA + PL` takes `196.6 us` (`8b`) / `104.3 us` (`4b`, `5.6 us` DMA overhead). Wall-outlet power metering is unmeasured (`reports/power.rpt` gives `1.757 W` Vivado estimate).

17. **What happens if `SW0` is flipped mid-inference or AXI-DMA stalls?**
    `SW0` passes through a 2-flip-flop synchronizer and is latched once at inference start in `rtl/precision_ctrl_fsm.v`, so flipping it mid-frame cannot corrupt an active layer. AXI4-Stream stalls are handled cleanly via `s_axis_tready` backpressure and verified in `reports/sim/mod1_serializer_bram.log`.

18. **What about the `CONFIG_META` comment mismatch and `STATUS[4]`/`leds[7]` flag?**
    In `rtl/axi_demo_if.v`, the comment on line 14 says `10'd16`, while the actual RTL on line 203 returns the live `rx_byte_cnt` counter. Also, `STATUS[4]` and `leds[7]` are tied to constant `1'b1` as a build indicator, while the actual zero-DSP guarantee is enforced by the Vivado and Yosys synthesis gates (`reports/summary.json`, `reports/yosys_synth_summary.json`).

19. **Is the browser Live Hand IMU sensor part of the ZedBoard hardware?**
    No — the platform uses only the ZedBoard and laptop, and the browser IMU is strictly labeled a software-side demo input. On 12 bundled raw IMU test windows, it shows `max_abs_error = 1.44112`, `RMSE = 0.1417`, `mean_pearson_r = 0.9609`, and `83.33%` (`10/12`) accuracy (`reports/imu_validation.json`).

20. **What are your biggest remaining risks and 1-line lab-PC fixes before scaling up?**
    First, move `act_hid_mem` to `ram_style = "distributed"` in `rtl/bit_serial_serializer_bram.v` line 58 to eliminate the 97 OOC `RAMB18E1` `$hold` warnings. Second, add `&& !s_axi_awready` / `&& !s_axi_wready` to `rtl/axi_demo_if.v` lines 122 & 128 to guard back-to-back AXI4-Lite writes, and add explicit early-`s_axis_tlast` reset/abort handling on `rtl/bit_serial_serializer_bram.v` line 113 if variable-length frames are ever streamed (then re-run `make impl` + `make fw` and capture `reports/hil.json`).
