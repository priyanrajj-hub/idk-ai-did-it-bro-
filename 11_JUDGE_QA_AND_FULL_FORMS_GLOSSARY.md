# 11 · Judge Q&A Defense Cheat Sheet & Full-Forms Glossary

---

## 1. Quick Judge Q&A (Crisp 2-Sentence Answers)

1. **How do you multiply without DSP48E1 slices or `*`?**  
   For each activation bit `b` from LSB to MSB, each PE conditionally adds `(weight << b)` (or subtracts on the MSB sign plane for signed FC1 inputs) when `x_bit == 1`. Shifts are fixed wiring muxes and adders carry `(* use_dsp = "no" *)`, proving **`0 / 220` DSP48E1** in Vivado and Yosys.
2. **Why is 4-bit mode `1.935x` faster instead of exactly `2.000x`?**  
   Pure bit-serial compute obeys `2,308 × B`, dropping from `18,464` to `9,232` cycles (**exact `2.000x`**). The fixed `642`-cycle overhead (`562` AXI-Stream RX + `80` prefetch/post) does not shrink with `B`, giving `19,106 / 9,874 = 1.935x`.
3. **How does the 16-PE PL compare to the ARM Cortex-A9 CPU (`sw/main.c`)?**  
   With `16` bit-serial PEs (`100 MHz` PL vs `666.67 MHz` Cortex-A9 `-O2`), calibrated ZedBoard telemetry (`reports/hil.json`, `COM14`) measures **PL `191.0 us` vs ARM `232.7 us` (`1.22x`)** in 8-bit and **PL `98.7 us` vs ARM `233.0 us` (`2.36x`)** in 4-bit (`1.18x`/`2.23x` including DMA), while saving **`2.66x` LUTs & `3.0x` dynamic power** at `0` DSP48E1.
4. **How do you avoid BRAM bandwidth bottlenecks?**  
   Each 16-weight word is read **once per input feature `i`** and held stable for all `B` bit-plane cycles (`8` or `4`), cutting BRAM reads by a factor of `B`.
5. **What happens if someone flips `SW0` mid-inference?**  
   `SW0` passes through a 2-FF synchronizer and is **latched only at the first accepted AXI4-Stream beat** of an inference (`active_mode`), so mid-flight toggles never corrupt the running vector — the new precision applies cleanly on the very next inference.
6. **How do you break exact ArgMax ties and guarantee no overflow?**  
   Module 4 uses strict `>` (`logit > max_logit`), so the lowest class index wins exact ties. Worst-case `561 × 128 × 128 = 9,191,424` fits inside signed **`26-bit`** accumulators (`±33.55M`, `3.65x` margin; observed max `337,081`).
7. **Why do you use power-of-two QAT shifts?**  
   Constraining quantization scales to powers of two turns floating-point requantization into pure **arithmetic right-shifts (`>>>`)** (`(11, 7)` for `W8A8`; `(7, 3)` for `W4A4`) with zero multipliers.
8. **Is the `95.22%` (4b) vs `94.88%` (8b) difference real?**  
   No — on `2,947` test samples, `10` samples is inside `±0.8%` binomial sampling noise (`95%` CI). We report it honestly without claiming 4-bit beats 8-bit.
9. **What happens on AXI4-Stream backpressure (`TVALID` gaps / `TREADY` low)?**  
   Module 1 drops `TREADY` while unpacking each 32-bit beat into 4 bytes (and when `rx_active == 0`), holding state cleanly across arbitrary `TVALID` gaps — verified in `tb_mod1_serializer_bram`, `tb_ps4_system`, and `verilator_2947_full`.
10. **Does the design have external sensors or violate Rule 6?**  
    No — the ZedBoard demo uses **only the ZedBoard + laptop USB**. The phone-motion IMU page in Vercel is strictly a software-only illustration (`83.33%` on `12` real samples).

Extended Q&A: [`docs/QA_CHEATSHEET.md`](docs/QA_CHEATSHEET.md) & [`docs/09_JUDGE_QA.md`](docs/09_JUDGE_QA.md).

---

## 2. Full Forms of Abbreviations (Appendix A)

Full interactive glossary in the web app (`Glossary` tab, [`judge_rag/public/data/glossary.json`](judge_rag/public/data/glossary.json)) and [`docs/GLOSSARY.md`](docs/GLOSSARY.md):

| Abbreviation | Full Form | Simple Meaning |
|---|---|---|
| **MAC** | Multiply-Accumulate | `acc = acc + a × b`, replaced here by bit-serial shift-and-add |
| **FPGA / SoC** | Field-Programmable Gate Array / System on Chip | Reconfigurable hardware fabric + hard ARM CPU on Zynq-7000 |
| **PS / PL** | Processing System / Programmable Logic | ARM Cortex-A9 side vs. custom Verilog FPGA side |
| **DSP48E1** | Digital Signal Processing 48-bit Slice (E1) | Built-in hardwired multiplier block (**`0 / 220` used**) |
| **LUT / FF / BRAM** | Look-Up Table / Flip-Flop / Block RAM | Logic, 1-bit register, and on-chip SRAM blocks |
| **AXI4-Stream / Lite** | Advanced eXtensible Interface 4 | `32b` DMA streaming bus / `32b` control & status register bus |
| **DMA / MM2S** | Direct Memory Access / Memory-Mapped to Stream | Moves vectors from DDR3 to PL without CPU copy loops |
| **MLP / ReLU / ArgMax** | Multi-Layer Perceptron / Rectified Linear Unit / Argument of the Maximum | `561→64→6` model, `max(0, x)`, highest-score class index |
| **QAT / STE** | Quantization-Aware Training / Straight-Through Estimator | Trains small integer weights to keep float-level accuracy |
| **W8A8 / W4A4** | 8-bit / 4-bit Weights & Activations | Runtime-selectable precision modes (`SW0=1` / `SW0=0`) |
| **WNS / TNS / WHS** | Worst Negative / Total Negative / Worst Hold Slack | Timing margins at `100 MHz` (`WNS >= 0`, `TNS = 0`, `WHS >= 0`) |
| **OOC / SDF / HIL** | Out-Of-Context / Standard Delay Format / Hardware-in-the-Loop | Isolated module synth / routed delay file / live board test |
| **UART / JTAG / XDC** | Universal Async Rx-Tx / Joint Test Action Group / Xilinx Design Constraints | Serial JSON link (`J14`) / programming (`J17`) / pin file |
| **UCI HAR** | Univ. of California Irvine Human Activity Recognition | `561`-feature, `6`-class smartphone motion benchmark |
