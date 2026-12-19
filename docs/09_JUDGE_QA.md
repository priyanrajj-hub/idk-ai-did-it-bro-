# Judge Q&A — PS 4: 20 Likely Questions & Crisp Answers

> **What is this file?** Twenty likely judge questions with plain-English 2-sentence answers citing exact evidence files from our repository.

---

1. **How do you multiply neural weights and inputs without DSP48E1 (`Digital Signal Processing 48-bit`) slices or `*` multipliers?**
   We split each input activation **LSB**-first (`Least Significant Bit`) into single-bit slices (`bit-planes`) `b = 0..B-1` and only add (`weight << b`) to a `26-bit` register when that bit is `1`. Because left-shifting by `0..7` is pure **LUT** (`Look-Up Table`) wiring and accumulation is plain addition/subtraction, zero hardware multipliers exist anywhere in `rtl/bit_serial_pe_array.v` or `rtl/ps4_bitserial_top.v`.

2. **How do you prove Vivado never slipped a hidden DSP48E1 into address math or adders?**
   We removed every `*` operator in all 5 **PL** (`Programmable Logic`) modules (replacing `tile*561` and `post_idx*26` with `case` multiplexers) and tagged all accumulators/adders with `(* use_dsp = "no" *)` in `rtl/bit_serial_pe_array.v` and `rtl/post_proc_argmax.v`. Both Yosys (`reports/yosys_synth_summary.json`) and Vivado post-synthesis/post-implementation **Tcl** (`Tool Command Language`) gates (`vivado/tcl/build_bd_and_impl.tcl`, `reports/vivado_impl_utilization.rpt`) automatically fail the build unless `DSP48E1 == 0` (`0 / 220` verified).

3. **Walk us through a concrete example like `weight 3 x activation 11`.**
   In binary `11` is `1011` (`8 + 0 + 2 + 1`), so starting from `0` the **PE** (`Processing Element`) processes bits LSB-first: `+3` (`b=0`), `+6` (`b=1`), skip (`b=2`), and `+24` (`b=3`), landing cleanly on `3 + 6 + 24 = 33`. Only one weight read from **BRAM** (`Block Random-Access Memory`) feeds all `B` bit-plane cycles (`rtl/bit_serial_serializer_bram.v`).

4. **How do you handle negative inputs in Layer 1 vs. positive outputs in Layer 2?**
   For signed Layer 1 (`FC1`) two's-complement inputs, the **MSB** (`Most Significant Bit`) **sign plane** (`b = B-1`) asserts `sign_plane = 1` in `rtl/precision_ctrl_fsm.v`, making the PE subtract `(w << (B-1))` instead of adding. For Layer 2 (`FC2`), inputs come after **ReLU** (`Rectified Linear Unit`) so they are non-negative (`>= 0`), and `sign_plane` stays `0` so all `B` planes add normally.

5. **Why does 4-bit mode (`SW0 = 0`) run nearly `2x` faster than 8-bit mode (`SW0 = 1`)?**
   Total compute cycles equal `ceil(N_out / 16) * N_in * B = 2,308 * B` (`18,464` compute cycles for `B = 8` vs. `9,232` for `B = 4`), plus `80` deterministic state-machine post-processing cycles (`rtl/precision_ctrl_fsm.v`). Including overheads, total inference cycles drop from `18,544` (`185.44 us` @ `100 MHz`) to `9,312` (`93.12 us`), giving an exact **`1.991x` speedup** (`reports/sim_results.json`).

6. **Wait — why did Vivado waveform screenshot `13` show cursor `#182910000` (`182.91 us`) instead of `185.44 us`?**
   `182.91 us` is simply a mid-inference snapshot during the final `FC2` (`64 -> 6`) compute loop before `FC2` post-processing finishes, and `18,291` cycles is `253` cycles short of the completed `18,544`-cycle `done_pulse`. Every simulation testbench (`tb/tb_mod3_precision_ctrl.v`, `tb/tb_ps4_system.v`, `tb/verilator_main.cpp`, `docs/CYCLE_COUNT.md`) measures exact `cycle_count = 18,544` (8-bit) and `9,312` (4-bit).

7. **How can a 26-bit accumulator guarantee zero overflow on 561 inputs?**
   In worst-case 8-bit `FC1`, every product is at most `128 * 128 = 16,384`, so `561` inputs sum to at most `561 * 16,384 = 9,191,424`, which fits in `25` signed bits (`2^24 = 16,777,216`). Choosing **`26` bits signed** (`[-33,554,432, +33,554,431]`) gives `> 3.6x` headroom including bias, verified against every sample in `golden/bitserial_ref.py` (`observed max = 337,081` in `golden/results.json`).

8. **Why use power-of-two quantization scales instead of floating-point or arbitrary integer scales?**
   General integer scaling (`M * acc >> n`) requires a multiplier (`M * acc`), which would violate the zero-multiplier rule or waste LUTs. Power-of-two **QAT** (`Quantization-Aware Training`, `golden/train_quantize.py`) converts requantization into `$signed(val) >>> shift` (`shifts = (11,7)` in 8b and `(7,3)` in 4b) inside `rtl/post_proc_argmax.v`, matching Python bit-for-bit with zero multipliers.

9. **How does 4-bit mode (`95.22%`) beat 8-bit (`94.88%`) and Float32 (`94.67%`) accuracy?**
   **UCI HAR** (`University of California Irvine Human Activity Recognition`) features are normalized to `[-1, +1]`, and our `4-bit` QAT uses **STE** (`Straight-Through Estimator`) training with an outlier penalty (`golden/train_quantize.py`) that acts like mild regularization while preventing FC2 logit saturation before **ArgMax** (`Argument of the Maximum`). Both modes exceed the `>= 92%` bar on all `2,947` unseen test vectors (`golden/results.json`).

10. **What happens if AXI-DMA (`Advanced eXtensible Interface Direct Memory Access`) pauses mid-packet (`TVALID = 0`) or Module 1 stalls (`TREADY = 0`)?**
    Module 1 (`rtl/bit_serial_serializer_bram.v`) only asserts `s_axis_tready` when `rx_active` is high and its 3-byte unpack buffer (`unpack_rem`) is empty, dropping `TREADY` automatically while unpacking `4` bytes from each `32-bit` beat. Both `tb/tb_mod1_serializer_bram.v` and `tb/tb_ps4_system.v` inject `TVALID` stalls and assert `TREADY` backpressure with `0` dropped features (`reports/sim_results.json`).

11. **Is AXI-DMA transfer time a bottleneck for inference?**
    No — one input vector is only `561` bytes packed into `141` `32-bit` AXI4-Stream beats (`~5.61 us` raw RX at `100 MHz`), whereas bit-serial compute takes `93.12 us` (4b) or `185.44 us` (8b). Compute dominates over `90%` of PL time (`docs/QA_CHEATSHEET.md`), and if batch throughput ever needed overlapping I/O, a ping-pong input **BRAM** would hide the `5.61 us` transfer completely.

12. **How many clock domains do you use, and how is mechanical switch `SW0` (`Slide Switch 0`) made safe?**
    The entire PL runs on one synchronous `100.00 MHz` clock (`FCLK_CLK0`) with synchronous active-low reset (`aresetn`), eliminating **AXI** asynchronous FIFO (`First-In, First-Out`) overhead (`vivado/tcl/build_bd_and_impl.tcl`). Slide switch `SW0` passes through a 2-flip-flop (`2-FF`) synchronizer (`sw0_meta -> sw0_sync`) and latches once at inference start (`rtl/precision_ctrl_fsm.v`), with `set_false_path` in `vivado/xdc/zedboard_ps4.xdc`.

13. **How did you close `100 MHz` timing (`WNS = +0.439 ns`) with zero latches?**
    We split `rtl/post_proc_argmax.v` into a 2-stage pipeline (Stage 1: `16:1` mux + `27-bit` bias add; Stage 2: ReLU + barrel shift + saturate + ArgMax), cutting critical-path depth nearly in half for only `5` extra cycles (`< 0.06%`). All sequential blocks use synchronous clocked assignments with full defaults, yielding **`0` latches** and **`Fmax = 104.59 MHz`** (`reports/vivado_timing_summary.rpt`).

14. **How much LUT area and dynamic power does bit-serial save over a conventional parallel MAC array?**
    In Vivado **OOC** (`Out-of-Context`) post-route comparisons (`reports/vivado_metrics.json`, `P = 16` PEs), our bit-serial PE array uses **`578` LUTs** and **`0.007 W`** dynamic power (`0` DSP48), whereas a `LUT`-multiplier MAC uses **`1,537` LUTs (`2.66x` larger)** and **`0.021 W` (`3.00x` higher power)**, and a `DSP`-MAC consumes **`16` DSP48E1 slices**.

15. **How much of the ZedBoard XC7Z020 BRAM budget do you use?**
    Our PL accelerator core (`ps4_core_0`) uses `22 RAMB36 + 2 RAMB18` (`23` `36 Kb`-equivalent tiles) for `w8_mem` (`2,308 x 128b`), `w4_mem` (`2,308 x 64b`), and `act_in_mem` (`561 x 8b`), plus `1 RAMB36` inside `axi_dma_0`. Total SoC BRAM usage is **`24 / 140` tiles (`17.14%`)**, leaving `> 82%` free (`reports/vivado_impl_utilization.rpt`).

16. **How does hardware ArgMax break exact ties deterministically?**
    `rtl/post_proc_argmax.v` scans the `6` saturated FC2 logits sequentially (`post_idx = 0..5`), seeding `max_logit` at `post_idx = 0` and updating `pred_class` only on strict `>` (`$signed(logit_sat) > $signed(max_logit)`). This guarantees the lowest class index wins exact ties, matching `hw_argmax()` in `golden/bitserial_ref.py` and verified by a dedicated tie-break test in `tb/tb_mod4_post_proc_argmax.v`.

17. **What runs on the ARM Cortex-A9 PS vs. the FPGA PL?**
    The **PS** (`Processing System`) strictly loads vectors from **DDR3** (`sw/model_data.h`), flushes cache (`Xil_DCacheFlushRange`), drives AXI-DMA (`0x4040_0000`) and AXI4-Lite (`0x4000_0000`), runs the unaccelerated `int32` C baseline (`XTime_GetTime`), and prints `115200 8N1` **UART** (`Universal Asynchronous Receiver-Transmitter`) telemetry (`sw/main.c`). All neural inference math runs in the 5 PL Verilog modules (`rtl/ps4_bitserial_top.v`).

18. **How did you verify bit-exactness across the full test set?**
    We ran `python3 tb/run_sims.py --tool all` (`reports/sim_results.json`): all `5` unit testbenches passed in Icarus Verilog, `tb_ps4_system.v` passed `20` vectors in both Icarus and Vivado `xsim`, and Verilator simulated **all `2,947` UCI HAR test vectors in BOTH `8-bit` (`94.88%`) and `4-bit` (`95.22%`) modes** with **`0` mismatches out of `5,894` runs**.

19. **What is the status of ARM vs. PL on-board benchmarking and the Phone Motion input in the web app?**
    Simulation, synthesis, timing (`WNS = +0.439 ns`), and mock **HIL** (`Hardware-in-the-Loop`) checks are complete, while live **ARM Cortex-A9 vs. PL** latency on the physical ZedBoard is **`pending`** until captured over `J14` USB-UART (`docs/08_RESULTS_AND_BENCHMARKS.md`). The Phone Motion widget in our web studio is explicitly labeled as a software-side demo input only and is not part of the ZedBoard hardware path.

20. **What are your next three optimizations beyond this 24-hour build?**
    First, **zero-bit skipping** skips clock cycles whenever `x_bit == 0` (~50% post-ReLU zeros plus leading MSB zeros), offering ~`1.8x–2.5x` extra dynamic speedup with zero accuracy change (`docs/QA_CHEATSHEET.md`). Second, doubling `P = 16 -> 32` PEs halves FC1 compute cycles while keeping total LUTs well under `10%`, and third, **ping-pong input BRAMs** hide the `5.61 us` DMA transfer completely.
