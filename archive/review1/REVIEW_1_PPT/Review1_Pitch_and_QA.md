> **SUPERSEDED ARCHIVE:** Superseded by final Vivado `WNS = +1.413 ns` and E2E `19,106` / `9,874` (`1.935x`) in `reports/summary.json`. Below `18,544` / `9,312` (`1.991x`) measured **compute + post only**.

# Review 1 Spoken Pitch (60 Seconds) & Judge Q&A — PS 4

---

## 60-Second Spoken Pitch Script (~145 Words)

> "Good afternoon, judges. We are building **Problem Statement 4: a MAC-Free Bit-Serial Neural Computation Engine** on the Digilent ZedBoard for UCI Human Activity Recognition (`561 -> 64 -> 6` MLP).
>
> Standard FPGA accelerators rely on DSP48 slices or wide LUT multipliers. Instead, we decompose every activation LSB-first across bit planes `b = 0` to `B-1` and compute `16` output neurons in parallel using pure shift-and-add/subtract LUT carry chains—achieving **0 out of 220 DSP48E1 slices** and zero `*` operators.
>
> Our weight BRAM is read once per input and held constant across all `B` bit-plane cycles. Toggling slide switch **`SW0`** switches dynamically between **8-bit (`W8A8`, `94.88%` accuracy, `18,544` compute + post only cycles)** and **4-bit (`W4A4`, `95.22%` accuracy, `9,312` compute + post only cycles — `1.99x` compute+post faster)** *(final E2E incl. AXIS load: `19,106` vs `9,874` = `1.935x`)*.
>
> We already verified bit-exactness across all `2,947` test samples in simulation and closed timing at **`100 MHz` (Review 1 `WNS = +0.439 ns`; superseded by final `WNS = +1.413 ns`) with `0` DSPs**, with live on-board ARM vs. PL UART capture next."

---

## 8 Likely Judge Questions & Short Crisp Answers

1. **Why use bit-serial shift-and-add instead of conventional parallel MACs?**
   Parallel `8b x 8b` MACs need either forbidden `DSP48E1` slices (`16` DSPs) or `1,537` LUTs in `P=16` PEs. Bit-serial computes one plane per cycle with only `578` LUTs (`2.66x` smaller LUT footprint and `3.00x` lower dynamic power in Vivado OOC) while scaling latency linearly with bit precision.

2. **How do you guarantee Vivado never uses a single DSP48E1 slice?**
   Three defenses: (a) zero `*` operators on data/index paths anywhere in the 5 PL modules; (b) `(* use_dsp = "no" *)` on `bit_serial_pe_array` accumulators and `post_proc_argmax` bias adders; (c) automated Yosys `synth_xilinx` and Vivado post-synth/post-impl Tcl gates that abort the build if `DSP48 != 0` (**verified `0/220`**).

3. **Why is 4-bit mode nearly 2x faster than 8-bit mode?**
   Compute cycles obey `ceil(N_out / P) * N_in * B = 2,308 * B`. Cutting `B` from `8` bit-planes to `4` halves the bit-serial inner loop from `18,464` to `9,232` compute cycles (measured total including FSM/post-proc: `18,544` vs `9,312` cycles = **`1.991x` speedup**).

4. **How does your hardware ArgMax work without extra comparators or DSPs?**
   `post_proc_argmax` scans the `6` FC2 logits sequentially (`post_idx = 0..5`) after bias add, right-shift, and signed saturation. Neuron `0` seeds `(best_logit, pred_class=0)`, and `1..5` update on strict `>` so the lowest class index deterministically wins exact ties.

5. **What happens if AXI-DMA stalls or toggles `TVALID` / `TREADY` mid-frame?**
   Module 1 (`bit_serial_serializer_bram`) tracks `rx_byte_cnt` (`0..560`) across all 4 unpacked bytes per 32-bit beat. It drops `s_axis_tready` whenever stalling between beats or outside `rx_active`, holding state cleanly until `s_axis_tvalid && s_axis_tready`—explicitly verified with stall injection in `tb_mod1_serializer_bram` and `tb_ps4_system`.

6. **How do you manage the accuracy vs. precision trade-off in 4-bit mode?**
   Naive post-training 4-bit quantization loses accuracy on outliers. We used Quantization-Aware Training (QAT) with Straight-Through Estimators (`STE`) constrained purely to power-of-two shift scales (`x_shift=3`, `shifts=(7,3)`), hitting **`95.22%`** on W4A4 vs **`94.88%`** on W8A8 (`N = 2,947`) with unsigned ReLU activations and `26-bit` overflow-free accumulators.

7. **What runs on the ARM PS vs. what runs in the PL?**
   The ARM PS strictly handles DDR3 vector loading (`model_data.h`), configuring AXI-DMA (`0x40400000`), polling AXI4-Lite telemetry (`0x40000000`), running the unaccelerated scalar C integer baseline (`XTime_GetTime`), and printing the UART demo (`115200 8N1`). All neural compute (BRAM serializer, 16 bit-serial PEs, precision FSM, bias/ReLU/shift/ArgMax, and LEDs) executes inside the PL at `100 MHz`.

8. **What is the biggest remaining risk between now and Review 3?**
   Physical ZedBoard board integration (cache coherency across `Xil_DCacheFlushRange` before AXI-DMA MM2S and matching live `SW0`/button debounce telemetry over UART). We mitigated this early by verifying `0x40000000`/`0x40400000`/`0x41200000` directly in `xparameters.h`, closing timing at `WNS = +0.439 ns @ 100 MHz`, and adding `sw/uart_capture.py`.
