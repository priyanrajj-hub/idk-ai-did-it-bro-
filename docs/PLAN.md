# PS 4 Execution Plan — MAC-Free Bit-Serial Neural Computation Engine

## Hard Constraints
1. **Zero DSP48E1 & Zero Hardware Multipliers:** No `*` operator on data signals anywhere in the accelerator RTL; `(* use_dsp = "no" *)` on adders/accumulators; automated Vivado & Yosys gates enforce `DSP48E1 == 0`.
2. **True PS–PL Co-Design:** All 5 mandatory modules execute in PL Verilog; ARM Cortex-A9 PS handles only data loading, AXI-DMA / AXI4-Lite orchestration, UART live demo UI, and the unaccelerated C reference baseline.
3. **Verification First:** Every core module has a self-checking testbench against `golden/` vectors before bitstream build, plus AXI-Stream `TVALID`/`TREADY` backpressure stall tests and full 2,947-sample system verification.
4. **100 MHz Timing Closure:** Single 100 MHz PL clock (`FCLK_CLK0`), synchronous active-low resets (`aresetn`), zero inferred latches, `WNS >= 0 ns`.

## Architecture Summary (561 -> 64 -> 6 UCI HAR MLP)
- **Quantization:**
  - `SW0 = 1` (**8-bit High-Accuracy Mode, W8A8**): signed 8-bit inputs (`B = 8`), signed 8-bit weights, unsigned 8-bit post-ReLU hidden activations (`B = 8`), power-of-two arithmetic right shifts.
  - `SW0 = 0` (**4-bit Fast Mode, W4A4**): signed 4-bit inputs (`B = 4`), signed 4-bit weights, unsigned 4-bit post-ReLU hidden activations (`B = 4`), power-of-two arithmetic right shifts.
- **Accumulator Sizing:** Worst-case magnitude `561 * 128 * 128 = 9,191,424` (+ signed bias) -> **26-bit signed accumulators** (`[-33,554,432, 33,554,431]`).
- **Parallelism & Cycle Law:** `P = 16` PEs in parallel.
  `Compute cycles = ceil(N_out / P) * N_in * B = (ceil(64/16)*561 + ceil(6/16)*64) * B = 2308 * B`
  - 8-bit (`B=8`): ~18,464 compute cycles (~185 us @ 100 MHz)
  - 4-bit (`B=4`): ~9,232 compute cycles (~92 us @ 100 MHz) -> ~2x cycle speedup.

## 5 Core PL Modules (`rtl/`)
1. `bit_serial_serializer_bram.v`: AXI4-Stream input loader, BRAM activation & dual-mode weight storage (`ram_style = "block"`), LSB-first bit-plane serializer holding weights constant across `B` plane cycles.
2. `bit_serial_pe_array.v`: 16-PE MAC-free bit-serial shift-and-add/sub array (`26-bit` accumulators, `(* use_dsp = "no" *)`, subtract on sign plane for signed inputs).
3. `precision_ctrl_fsm.v`: Dynamic precision FSM controlled by synchronized slide switch `SW0` (or AXI4-Lite override) sequencing `FC1 -> Post1 -> FC2 -> Post2`.
4. `post_proc_argmax.v`: Bias add, ReLU, arithmetic right-shift requantization, saturation, and 6-class hardware ArgMax.
5. `axi_demo_if.v`: AXI4-Lite slave register file (control, status, `0 DSP48` flag, prediction, cycle counter, 4b/8b comparison registers, accuracy counters) + ZedBoard `LD[7:0]` LED driver.
