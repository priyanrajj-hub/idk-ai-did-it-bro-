# Technical Q&A Cheat Sheet — PS 4: MAC-Free Bit-Serial Neural Computation Engine

Prepare to defend these exact architectural, numerical, and implementation details in Reviews 1–3:

---

## 1. Zero DSP48E1 & Zero Hardware Multipliers (`*`)
- **How do we compute neural dot products without `*` or DSP48E1?**
  Every input activation $x_i$ is decomposed LSB-first into bit-planes $b \in \{0, \dots, B-1\}$. When $x_i[b] = 1$, PE $p$ adds (or subtracts on the sign bit-plane $b = B-1$ for signed FC1 inputs) the weight word shifted left by $b$: `(sext(w[p]) << b)`. Because $b$ is $0 \dots 7$, the shift is a pure LUT barrel-shift / wiring mux, and the PE only needs a 26-bit add/sub unit (`CARRY4` carry chain).
- **How do we guarantee Vivado does not infer a DSP48E1 on the 26-bit adders or address calculations?**
  1. Zero `*` operators exist anywhere in the 5 accelerator modules (`tile_idx * 561` is a 4-way LUT mux; `acc_in[post_idx * 26]` is a 16:1 `case` mux).
  2. `(* use_dsp = "no" *)` is applied on `bit_serial_pe_array`, `acc_reg`, `acc_add`/`acc_sub`/`acc_next`, and `post_proc_argmax`'s 27-bit bias adder.
  3. Automated Yosys (`synth_xilinx`) and Vivado post-synth/post-impl Tcl gates (`get_cells -filter {PRIMITIVE_TYPE =~ ARITHMETIC.DSP.*}`) fail the build if count != 0.

## 2. DMA Overhead & Bottleneck Analysis
- **How large is one input transfer and what is the DMA overhead?**
  - Each UCI HAR vector has `561` 8-bit features packed into `141` 32-bit AXI-Stream beats (`564` bytes over HP0 @ 100 MHz).
  - AXI-Stream RX + FSM handover is `562` cycles (`5.62 us` @ 100 MHz); total end-to-end PL latency (`first AXIS beat -> done_pulse`) is **`19,106` cycles (`191.06 us`)** in 8-bit mode (`562 + 18,464 + 80`) and **`9,874` cycles (`98.74 us`)** in 4-bit mode (`562 + 9,232 + 80`, `1.935x` end-to-end / `1.991x` compute+post). Compute accounts for **>93% of latency** (`96.6%` in 8b, `93.5%` in 4b), so DMA is NOT the bottleneck for single-sample inference!
  - **Next optimization if scaling up batch throughput:** Double-buffer (ping-pong) the `561 x 8b` input BRAM so AXI-DMA streams vector $k+1$ concurrently while the PE array computes vector $k$, hiding the `5.61 us` RX time completely; widen `s_axis_tdata` to 64-bit HP0 or write 4 bytes/cycle into banked BRAMs.

## 3. Numerical Precision & Quantization Error
- **Why power-of-two scales instead of arbitrary float scales?**
  Arbitrary integer scales `M / 2^n` require a hardware multiplier (`M * acc`) in the requantization unit, which would violate the zero-multiplier rule or consume DSPs. Restricting scales to powers of two turns requantization into `$signed(val) >>> shift_amt` (zero hardware cost, bit-exact match across Python, C, and Verilog).
- **How are signed inputs vs. unsigned hidden activations handled?**
  - **FC1 inputs (`X`):** Signed two's complement (`[-128, 127]` or `[-8, 7]`). Two's-complement value is $-x[B-1]2^{B-1} + \sum_{b=0}^{B-2} x[b]2^b$, so `sign_plane = 1` subtracts on $b = B-1$.
  - **FC1 post-ReLU hidden outputs (`H`):** Non-negative (`[0, 255]` or `[0, 15]`). In **FC2**, `layer_sel = 1` disables `sign_plane` so **all $B$ bit-planes are added** as unsigned integers.
- **Why is 4-bit mode (`W4A4`) competitive with 8-bit (`W8A8`) on UCI HAR?**
  UCI HAR features are normalized to `[-1, 1]` and trained with QAT Straight-Through Estimators (`STE`) directly in integer-shift space (`x_shift_scale=3`, `shifts=(7,3)`), plus a gentle outlier penalty in 4-bit so FC2 logits rarely clip before ArgMax.
- **Why 26-bit signed accumulators?**
  Worst-case 8-bit FC1 magnitude is $561 \times 128 \times 128 = 9,191,424 < 2^{24}$ (needs 25 bits signed without bias; adding signed bias headroom -> **26 bits signed**, $[-33,554,432, +33,554,431]$, giving $>3.6\times$ safety margin).

## 4. Clock Domains & Timing Closure
- **How many clock domains does the accelerator use?**
  **One single synchronous 100 MHz clock domain** driven by Zynq PS7 `FCLK_CLK0` (`10.000 ns` period) with synchronous active-low `aresetn` from `proc_sys_reset_0`. There are no CDC FIFOs needed between DMA, Interconnect, and `ps4_bitserial_top`.
- **How is the asynchronous mechanical slide switch `SW0` handled safely?**
  `SW0` passes through a dedicated 2-stage flip-flop synchronizer (`sw0_meta -> sw0_sync`) inside `precision_ctrl_fsm.v`, sampled once at inference start (`active_mode`) so toggling `SW0` mid-inference cannot corrupt an in-flight layer! A `set_false_path` constraint covers the human-rate GPIO ports.
- **Why pipeline `post_proc_argmax` by 1 stage?**
  Separating the 16:1 accumulator mux + 27-bit bias add (`Stage 1`) from ReLU + barrel right-shift + saturation + ArgMax compare (`Stage 2`) cuts critical-path logic depth roughly in half at a cost of only 5 extra cycles per inference (< 0.06% latency overhead), securing comfortable `WNS >= 0 ns` at 100 MHz.

## 5. Next Optimizations (Future Roadmap)
1. **Zero-bit skipping:** Skip clock cycles where `x_bit == 0` across a feature vector (since activations after ReLU are ~50% sparse and MSB planes of small values are 0, skipping zero bits gives an additional **1.8x–2.5x dynamic speedup** without changing accuracy!).
2. **Increase parallelism $P = 32$ or $P = 64$:** Because `ps4_core_0` uses only `1,376` LUTs (`2.59%` of XC7Z020, per `reports/vivado_impl_util_hier.rpt`; full SoC is `2,879 / 53,200 = 5.41%`), doubling $P$ from 16 to 32 halves FC1 compute cycles to ~`9.2k` (8b) / `4.6k` (4b) cycles while keeping 0 DSP48E1.
3. **Ping-Pong Input BRAM:** Overlap AXI-DMA frame loading with bit-serial compute for continuous sensor streaming.
