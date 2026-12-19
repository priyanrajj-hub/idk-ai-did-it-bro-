# Observed Results & Benchmarks — PS 4

> **What is this file?** Auto-generated benchmark report produced by `tools/gen_docs.py` strictly from measured JSON artifacts in `reports/` and `golden/results.json` (unmeasured board metrics remain explicitly marked `pending`).

Generated at: `2026-12-19 14:26:53 UTC`

---

## 1. Source Data Provenance & Timestamps

| Dataset / Metric Group | Source File Used | Source Timestamp | Mode |
|---|---|---|---|
| Golden metrics | `golden/results.json` | `2026-12-19 14:01:02 UTC` | primary |
| Vivado / Impl summary | `reports/summary.json` | `2026-12-19 14:03:14 UTC` | primary |
| Simulation summary | `reports/sim/summary.json` | `2026-12-19 14:02:30 UTC` | primary |
| MAC vs Bit-Serial | `reports/mac_vs_bitserial.json` | `2026-12-19 14:03:14 UTC` | primary |
| HIL verification | `reports/hil.json` | `2026-12-19 14:03:16 UTC` | primary |
| On-board ARM UART | `reports/arm_uart_measured.json` | `2026-12-19 14:26:34 UTC` | primary |

---

## 2. Quantization Accuracy & 26-Bit Accumulator Safety (`golden/results.json`)

- **Dataset & Topology:** **UCI HAR** (`University of California Irvine Human Activity Recognition`, `UCI_HAR`, `561->64->6`, `7,352` train / `2,947` test samples).
- **Power-of-Two Right-Shift Scales:** `W8A8` (`8-bit Weights, 8-bit Activations`) `(shift1=11, shift2=7)`; `W4A4` (`4-bit Weights, 4-bit Activations`) `(shift1=7, shift2=3)`.

| Model Variant | UCI HAR Test Accuracy (`N = 2,947`) | Target Bar | Accumulator Peak Observed (`FC1`, `FC2`) |
|---|---:|---|---|
| **Float32 Baseline** | `94.67%` | Reference | — |
| **8-bit (`SW0 = 1` [`Slide Switch 0`], `W8A8`)** | **`94.88%`** | `>= 92.00%` (**PASS**) | `(337,081, 29,462)` |
| **4-bit (`SW0 = 0`, `W4A4`)** | **`95.22%`** | Fast Mode (**PASS**) | `(2,358, 95)` |

- **Overflow Proof (`26-bit` signed range `[-33,554,432, +33,554,431]`):** Worst-case theoretical sum `561 * 128 * 128 = 9,191,424` stays safely inside `26-bit` signed bounds (`> 3.6x` margin).

---

## 3. FPGA Resource Utilization, `100 MHz` Timing & `0-DSP48` Proof (`xc7z020clg484-1`)

| Resource / Timing Metric | Vivado `2026.1` Post-Impl (Full **SoC** [`System on Chip`]) | Yosys `synth_xilinx` (Standalone `ps4_bitserial_top`) |
|---|---|---|
| **Slice LUTs** (`Look-Up Tables`) | `2883 / 53200 (5.42%)` | `2005 / 53,200` |
| **Slice Registers (FFs)** (`Flip-Flops`) | `2708 / 106400 (2.55%)` | `812 / 106,400` |
| **Block RAM (BRAM36 eq.)** (`Block Random-Access Memory`) | `24 / 140 (17.14%)` | `9 RAMB36 + 10 RAMB18` |
| **DSP48E1 Slices** (`Digital Signal Processing`) | **`0 / 220 (0.00%)`** (HARD GATE `= 0`) | **`0`** (HARD GATE `= 0`) |
| **Inferred Latches** | **`0`** | **`0`** |
| **WNS @ `100 MHz`** (`Worst Negative Slack`) | **`+0.439 ns`** (`TNS = 0.0 ns` [`Total Negative Slack`], `WHS = +0.037 ns` [`Worst Hold Slack`]) | `n/a` (timing closed in Vivado) |
| **Achieved `Fmax`** (`Maximum Clock Frequency`) | **`104.59 MHz`** | `n/a` |
| **On-Chip Power** | `1.766 W` (Dynamic `1.619 W`, Static `0.148 W`, PS7 `1.539 W`) | `n/a` |
| **Bitstream (`reports/ps4_system_wrapper.bit`)** | `Present (4,045,773 bytes)` | — |

---

## 4. Dynamic Precision Scaling (`SW0`) & Simulation Suites *(Simulation)*

- **8-bit Mode (`SW0 = 1`, Simulation):** **`18,544`** cycles = **`185.44 us`** @ `100 MHz` | Verilator `N = 2,947` accuracy: **`2796/2947 (94.88%)`**
- **4-bit Mode (`SW0 = 0`, Simulation):** **`9,312`** cycles = **`93.12 us`** @ `100 MHz` | Verilator `N = 2,947` accuracy: **`2806/2947 (95.22%)`**
- **8-bit -> 4-bit Speedup (Simulation):** **`1.991x`** | **RTL** (`Register-Transfer Level`) vs. Golden Mismatches: **`0`**

| Verification Suite | Status | Runtime | Summary Log |
|---|---|---:|---|
| `mod1_serializer_bram` | **PASS** | `0.42 s` | PASS: tb_mod1_serializer_bram (AXI-Stream stalls, TREADY backpressure, 8b/4b weights & planes) |
| `mod2_pe_array` | **PASS** | `0.7 s` | PASS: tb_mod2_pe_array (16 PEs, 8b/4b signed & unsigned, +/-9.19M worst-case verified) |
| `mod3_precision_ctrl` | **PASS** | `0.15 s` | PASS: tb_mod3_precision_ctrl (8b=18544 cyc, 4b=9312 cyc, speedup=1.991x) |
| `mod4_post_proc_argmax` | **PASS** | `0.01 s` | PASS: tb_mod4_post_proc_argmax (ReLU, shifts, saturation, 20 golden FC2 vectors, tie-break) |
| `mod5_axi_demo_if` | **PASS** | `0.0 s` | PASS: tb_mod5_axi_demo_if (AXI4-Lite skews, 0-DSP flag, 4b/8b telemetry, LEDs) |
| `sys_vcd_1` | **PASS** | `1.76 s` | PASS: tb_ps4_system (N=1 | 8b acc=1/1 (100.00%) @ 18544 cyc | 4b acc=1/1 (100.00%) @ 9312 cyc | speedup=1.991x) |
| `sys_iverilog_20` | **PASS** | `24.9 s` | PASS: tb_ps4_system (N=20 | 8b acc=20/20 (100.00%) @ 18544 cyc | 4b acc=20/20 (100.00%) @ 9312 cyc | speedup=1.991x) |
| `verilator_2947_full` | **PASS** | `7.8 s` | PASS: verilator_2947_full (N=2947 | 8b acc=2796/2947 (94.88%) @ 18544 cyc | 4b acc=2806/2947 (95.22%) @ 9312 cyc | speedup=1.991x | 0 mismatches) |
| `xsim_20` | **PASS** | `35.69 s` | PASS: tb_ps4_system (N=20 | 8b acc=20/20 (100.00%) @ 18544 cyc | 4b acc=20/20 (100.00%) @ 9312 cyc | speedup=1.991x) |

---

## 5. MAC-Free Bit-Serial (`P = 16` PEs [`Processing Elements`]) vs. Conventional Parallel MAC (`Multiply-Accumulate`) Baseline

| Design (`P = 16` Parallel PEs) | Vivado **OOC** (`Out-of-Context`) LUTs | Vivado OOC FFs | Vivado OOC DSP48E1 | Vivado OOC Dyn Power / `Fmax` | Yosys LUTs | Yosys DSP48E1 |
|---|---:|---:|---:|---|---:|---:|
| **Bit-Serial PE Array (Ours)** | **`578`** | `416` | **`0`** | **`0.007 W`** / `299.76 MHz` | **`866`** | **`0`** |
| **Conventional MAC (`FORCE_LUT = 1`)** | `1537` (`2.66x` larger) | `416` | `0` | `0.021 W` (`3.00x` higher) / `366.84 MHz` | `2653` (`3.06x` larger) | `0` |
| **Conventional MAC (`FORCE_LUT = 0`, DSP)** | `37` | `0` | **`16`** | `0.018 W` / `n/a (0 slice FFs)` | `2` | `16` |

---

## 6. Hardware-in-the-Loop (HIL) & Live ARM Cortex-A9 PS vs. FPGA PL Speedup

- **HIL Mode:** `mock` (`mock`) | **Status:** **PASS**
- **Samples Tested:** `50` | **8-bit Correct:** `46` | **4-bit Correct:** `46` | **Mismatches:** `0`

| Mode | **FPGA** (`Field-Programmable Gate Array`) **PL** (`Programmable Logic`) Compute Latency (`100 MHz`) | **ARM** (`Advanced RISC Machine`) Cortex-A9 C Baseline (On-Board **USB-UART** [`Universal Serial Bus to Universal Asynchronous Receiver-Transmitter`]) | Measured Speedup (ARM / PL) |
|---|---|---|---|
| **8-bit (`W8A8`)** | `185.44 us` (`18,544` cyc, Simulation / Deterministic) | `63.85 us` | `0.33x` |
| **4-bit (`W4A4`)** | `93.12 us` (`9,312` cyc, Simulation / Deterministic) | `63.84 us` | `0.65x` |
