# PS 4: MAC-Free Bit-Serial Neural Computation Engine

![DSP48E1 Zero](https://img.shields.io/badge/DSP48E1-0%20%2F%20220%20(0%25)-10b981?style=flat-square) ![Timing WNS](https://img.shields.io/badge/100%20MHz%20Timing-WNS%20%2B1.413%20ns-10b981?style=flat-square) ![RTL Parity](https://img.shields.io/badge/Verilator%202%2C947x2-0%20Mismatches-10b981?style=flat-square) ![UCI HAR Accuracy](https://img.shields.io/badge/UCI%20HAR-8b%2094.88%25%20%7C%204b%2095.22%25-0ea5e9?style=flat-square) ![PE Comparison](https://img.shields.io/badge/16--PE%20vs%20LUT--MAC-2.66x%20LUT%20%7C%203.0x%20Power-0ea5e9?style=flat-square) ![License MIT](https://img.shields.io/badge/License-MIT-22c55e?style=flat-square)

> **Built for Zed Rush 24-Hour FPGA Hackathon (`DREAM`, Amrita Chennai)** · **Team *"IDK AI DID IT BRO"*:** **PRIYANRAJ J** (`CCE25020`), **MAHADEVAN MS** (`CCE25004`)  
> **Live Vercel Hardware Workbench (WebSerial + Kinetic Hologram + Hardware Terminal + Judge RAG):** https://ps4-judge-rag.vercel.app  
> **Full 17-Page IEEE Report:** [`PS4_ZedRush_Final_Report.pdf`](PS4_ZedRush_Final_Report.pdf) · **7-Slide Deck:** [`PS4_BitSerial_ZedRush_Final.pptx`](docs/PS4_BitSerial_ZedRush_Final.pptx)  
> **Live `SW0` Toggle Hardware Video:** [`demo_sw0_live_toggle.mp4`](docs/board_evidence/demo_sw0_live_toggle.mp4) · **Judge Fast-Track:** [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md) · **Flashable `BOOT.BIN`:** [`release/`](release/README.md)

![Powered Digilent ZedBoard Running PS 4 MAC-Free Bit-Serial Neural Engine](docs/board_evidence/05_zedboard_powered_done_leds_lit.jpg)

---

## Problem Statement -> Engineering Solution

| PS 4 Constraint / Challenge | Our MAC-Free Architecture & Solution | Measured Proof |
|---|---|---|
| **Zero DSP48E1 & Zero `*` Hardware Multipliers** | Replace multipliers with LSB-first **bit-plane shift-and-add** across `P=16` PEs (`x[b] ? (w << b) : 0`, subtracting MSB sign plane) + `(* use_dsp = "no" *)` pragmas | **`0 / 220` DSP48E1 (`0.0%`)** in Vivado Impl & Yosys `0.71+140` |
| **Power-of-Two Quantized DNN (`UCI HAR 561 -> 64 -> 6`)** | QAT with strictly power-of-two arithmetic right shifts (`W8A8` shifts `11/7`, `W4A4` shifts `7/3`) and `26`-bit signed overflow-proof accumulators | **W8A8 `94.88%` (`2,796/2,947`)**, **W4A4 `95.22%` (`2,806/2,947`)** |
| **Dynamic Precision Scaling via Physical Switch `SW0`** | `SW0` synchronized & latched cleanly at inference start: `1` executes `8` bit-planes (`19,106` cyc), `0` executes `4` bit-planes (`9,874` cyc) without reset | **`1.935x`** end-to-end speedup (`18,544`/`9,312` compute+post = `1.991x`) |
| **True PS–PL Partition @ `100 MHz` Timing Closure** | All **5 mandatory modules** run in Verilog PL (`ps4_core_0` via AXI-DMA MM2S + AXI4-Lite + `Zedboard-Master.xdc`); ARM PS only loads frames, runs `-O2` C baseline & UART telemetry | **`WNS = +1.413 ns`**, `TNS = 0.0 ns`, **`Fmax = 116.46 MHz`**, `0` latches |
| **Honest Confidence Calibration (No `100.0%` Claim)** | Calibrated probability combines NLL-fitted Temperature Scaling ($\tau_8 = 11$, cutting `NLL 0.782 -> 0.177`) with a Laplace test-error prior ($\varepsilon_8 = 5.15\%$), preserving bit-exact PL `ArgMax` | Ceiling **`<= 95.7%` (`8b`)** / **`<= 96.0%` (`4b`)** with live margin & entropy HUD |

---

## Live Vercel Hardware Workbench (`https://ps4-judge-rag.vercel.app`)

Interactive **WebSerial (`115200 8N1` `COM` port)** hardware deck, **60 FPS Kinetic Activity Hologram** (level Walking treadmill + ascending/descending Staircase modes), **Hardware Terminal**, **Calibrated No-`100%` Confidence Math**, and **Grounded Judge Q&A RAG**:

| Kinetic Walking Hologram & Calibrated Telemetry | Connected ZedBoard Silicon Lock (`Walking Upstairs` Stairs) |
| :---: | :---: |
| ![Vercel Live Dashboard Walking Hologram and Telemetry](docs/board_evidence/12_vercel_live_hologram_terminal_ui.png) | ![Vercel Live Connected ZedBoard Ascending Stairs Hologram](docs/board_evidence/13_vercel_live_zedboard_connected_hologram.png) |
| *Cloud Bit-Exact Engine showing live Walking Hologram, `P=16` PL pipeline, ZedBoard LEDs/Switches/AXI4-Lite registers, and `95.4% cal.` (never `100%`).* | *Live ZedBoard connection locks the Hologram into emerald Silicon Lock (`ZEDBOARD PL · SW0=8b · 19106 cyc · 0/220 DSP48`) with `35.9x` measured speed readout.* |

| Confidence Score Math & Interactive Hardware Terminal | Real Physical `COM14` ZedBoard WebSerial Capture |
| :---: | :---: |
| ![Calibrated Confidence Math Breakdown and Interactive Hardware Terminal](docs/board_evidence/14_vercel_live_confidence_math_terminal.png) | ![Real WebSerial Live Connected COM14](docs/board_evidence/10_webserial_live_connected_com14.jpg) |
| *Displays $P_{\text{cal}}(c\|z) = (1 - \varepsilon)\,\text{softmax}(z_c / \tau) + \varepsilon/6$ with Logit Margin ($\Delta z = 68$), Temp $\tau$, Laplace $\varepsilon$, Entropy $H(P)$, and `ttyPS0` UART terminal.* | *Real `Cypress-USB2UART-Ver1.0G (COM14)` session in Chrome driving the deployed Vercel workbench live from the Digilent ZedBoard.* |

---

## Live ZedBoard Verification Verdict: Accelerator Works Properly ✅

> **Hardware Verdict (`COM14`, `N=300`, `100 MHz` PL):** **The MAC-Free Bit-Serial PL Accelerator is working properly on physical ZedBoard silicon (`xc7z020clg484-1`).**  
> Hardware link check passes **`Magic=0x5053 (OK) | 0-DSP48=1 | GPIO_SW=0x00 | AXI-DMA=READY`**, achieves **`300 / 300` bit-exact Golden match in BOTH 8-bit and 4-bit modes (`0` mismatches)**, uses **`0 / 220` DSP48E1 slices**, and outperforms the `667 MHz` ARM Cortex-A9 `-O2` CPU baseline (**`1.21x` faster in 8-bit, `2.35x` faster in 4-bit, `1.93x` 8b->4b PL scaling**).

### Live On-Board Vitis Benchmark Suite (`all_benchmarks_suite`, `COM14`, `N=300`)

| Metric | **Just PS Alone (ARM `-O2`)** | **Just PL Alone (FPGA `100 MHz`)** | **Whole System (`PS + AXI-DMA + PL`)** | Tick |
|---|---|---|---|---|
| **8-bit (`W8A8`) Latency** | `232.6 us` | **`191.0 us`** (`19,106` cyc) | **`196.7 us`** (`DMA+PL E2E`) | ✅ **PASS** |
| **4-bit (`W4A4`) Latency** | `232.8 us` | **`98.7 us`** (`9,874` cyc) | **`104.3 us`** (`DMA+PL E2E`) | ✅ **PASS** |
| **Speedup vs. ARM PS (`8b` / `4b`)** | `1.00x` / `1.00x` *(baseline)* | **`1.21x` / `2.35x`** | **`1.18x` / `2.23x`** | ✅ **PASS** |
| **Accuracy (`8b` / `4b`, `N=300`)** | `295 / 293` (`98.33%` / `97.67%`) | `295 / 293` (`0-DSP48`) | `295 / 293` (`0-DSP48`) | ✅ **PASS** |
| **8b -> 4b PL Speedup & Parity** | `1.00x` *(32b ARM CPU ops)* | **`1.93x` PL Speedup · `300/300` Match (`8b` & `4b`)** | **`300/300` Bit-Exact End-to-End** | ✅ **PASS** |

| Live `COM14` Board Comparison Table (`all_benchmarks_suite`, `N=300`) | Vitis Unified IDE `2026.1` `pl_only_bench` (`0` ARM Math, Build ✅) |
| :---: | :---: |
| ![Live COM14 Vitis All-In-One Benchmark Table](docs/board_evidence/18_zedboard_all_benchmarks_suite_clean_table_com14.png) | ![Vitis 2026.1 pl_only_bench Build Passed](docs/screenshots/26_vitis_2026_1_pl_only_bench_build_ok.png) |

---

## Verified Headline Scorecard (`reports/summary.json` & `golden/results.json`)

Every number below is read directly from generated verification files — zero invented metrics:

| Criterion | Verified Result | Source / Proof File | Status |
|---|---|---|---|
| **Hard Rule 1 — Zero DSP48 / No `*`** | **`0 / 220` DSP48E1 (`0.0%`)** in Vivado + Yosys `0.71+140`; no `*` on data paths | [`05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md`](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md) | ✅ **PASS** |
| **Hard Rule 2 — 5 PL Modules + PS Role** | All **5** core modules in PL; ARM handles DMA, AXI4-Lite, UART UI & `-O2` C baseline | [`02_ARCHITECTURE_AND_5_MODULES.md`](02_ARCHITECTURE_AND_5_MODULES.md) | ✅ **PASS** |
| **Hard Rule 3 — Full Verification Parity** | **5/5** module TBs + **`2,947 x 2`** Verilator RTL (`0` mismatches) + SDF (`0` X-states) | [`06_VERIFICATION_AND_WAVEFORMS.md`](06_VERIFICATION_AND_WAVEFORMS.md) | ✅ **PASS** |
| **Hard Rule 4 — 100 MHz Timing & Latches** | **`WNS = +1.413 ns`**, **`TNS = 0.0 ns`**, **`WHS = +0.03 ns`**, **`Fmax = 116.46 MHz`**, **`0` latches** | [`07_VIVADO_UTILIZATION_TIMING_POWER.md`](07_VIVADO_UTILIZATION_TIMING_POWER.md) | ✅ **PASS** |
| **SoC Resource Utilization (`XC7Z020`)** | **`2,879` LUTs (`5.41%`)**, **`2,701` FFs (`2.54%`)**, **`24.5` BRAM36 (`17.5%`)**, **`0` DSP48** | [`reports/summary.json`](reports/summary.json) | ✅ **PASS** |
| **UCI HAR Accuracy (`561 -> 64 -> 6`)** | Float32 **`94.67%`** · `W8A8` **`94.88%`** (`2,796/2,947`) · `W4A4` **`95.22%`** (`2,806/2,947`) | [`04_GOLDEN_MODEL_AND_ACCURACY.md`](04_GOLDEN_MODEL_AND_ACCURACY.md) | ✅ **PASS** |
| **Dynamic `SW0` Precision Scaling** | `8b` (`SW0=1`) **`19,106` cyc (`191.06 us`)** vs `4b` (`SW0=0`) **`9,874` cyc (`98.74 us`)** -> **`1.935x`** (`18,544`/`9,312` compute+post = `1.991x`) | [`09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md`](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | ✅ **PASS** |
| **16-PE OOC Area & Power vs LUT-MAC** | **`578` LUTs / `0.007 W`** (Ours) vs **`1,537` LUTs / `0.021 W`** (LUT-MAC) -> **`2.66x` fewer LUTs, `3.0x` lower dyn power** | [`08_BENCHMARKS_AND_MAC_COMPARISON.md`](08_BENCHMARKS_AND_MAC_COMPARISON.md) | ✅ **PASS** |
| **SoC Power (`reports/power.rpt`)** | **`1.757 W`** total (`1.539 W` PS7 + **`0.071 W` PL dynamic** + `0.147 W` static, vectorless) | [`proofs/05_rule_benchmarks_and_power.md`](proofs/05_rule_benchmarks_and_power.md) | ✅ **PASS** |

### 4-Way Timing, Throughput & Speedup Comparison (`Pure C` vs. `Just PS` vs. `Just PL` vs. `Whole System`)

| Metric | **1. Pure C Alone** *(Host GCC `-O2`)* | **2. Just PS Alone** *(ARM Cortex-A9 `-O2`)* | **3. Just PL Alone** *(`ps4_core_0 @ 100 MHz`)* | **4. Whole System** *(`PS + DMA + PL`, `BOOT.BIN`)* |
|---|---|---|---|---|
| **Source / ELF** | [`sw/c_standalone_bench.c`](sw/c_standalone_bench.c) + [`sw/ps4_c_infer.h`](sw/ps4_c_infer.h) | [`sw/ps_only_bench.c`](sw/ps_only_bench.c) (`ps_only_bench.elf`, `584,556` B) | [`rtl/ps4_bitserial_top.v`](rtl/ps4_bitserial_top.v) + [`sw/pl_only_bench.c`](sw/pl_only_bench.c) (`629,080` B) | [`sw/main.c`](sw/main.c) (`ps4_demo_app.elf` / [`release/BOOT.BIN`](release/BOOT.BIN)) |
| **8-bit (`W8A8`) Latency** | `12.099 us` live (`12.9502 us` JSON) | **`232.7 us`** *(Global Timer `COM14`)* | **`191.06 us`** (`19,106` cyc) | **`196.6 us`** (`191.0 us` PL + `5.6 us` DMA) |
| **4-bit (`W4A4`) Latency** | `9.920 us` live (`10.1975 us` JSON) | **`232.9 us`** *(Global Timer `COM14`)* | **`98.74 us`** (`9,874` cyc) | **`104.3 us`** (`98.7 us` PL + `5.6 us` DMA) |
| **Live `all_benchmarks_suite` (`N=300`, `COM14`)** | — *(Host C above)* | `232.6 us` (`8b`) / `232.8 us` (`4b`) | `191.0 us` (`8b`) / `98.7 us` (`4b`, **`1.93x` 8b->4b**) | `196.7 us` (`8b`, `1.18x`) / `104.3 us` (`4b`, **`2.23x`**) |
| **Throughput (`8b` / `4b` FPS)** | `77,218.9` / `98,063.1 inf/s` | `4,297` / `4,294 inf/s` | **`5,234` / `10,128 inf/s`** | **`5,086` / `9,588 inf/s`** |
| **8b -> 4b Speedup** | `1.27x` *(host cache)* | **`1.00x`** *(fixed `32b` ARM ops)* | **`1.935x` E2E** (`2.000x` compute) | **`1.88x` E2E** (`196.6` -> `104.3 us`) |
| **Speedup vs. ZedBoard ARM PS** | Laptop x86 CPU | `1.00x` (baseline) | **`1.22x` (`8b`) / `2.36x` (`4b`)** | **`1.18x` (`8b`) / `2.23x` (`4b`)** |
| **Accuracy / Bit-Exact** | `295/300 (98.33%)` / `293/300 (97.67%)` (`0` mismatch) | Bit-exact match (`0` mismatch) | **`94.88%` / `95.22%` (`N=2,947`, `0/5,894` mismatch)** | **`50/50` HIL + `300/300` Suite (`COM14`, `0` mismatch)** |
| **DSP48E1 & Area / Power** | Laptop CPU | PS7 only (`1.539 W` est.) | **`0 / 220` DSP48**, `578` LUT (`PE16`), `WNS +1.413 ns` | **`0 / 220` DSP48**, `2,879` LUT (`5.41%`), `1.757 W` est. (`0.071 W` PL) |

### Vivado `2026.1` Utilization, `100 MHz` Timing Closure & Power (`XC7Z020-CLG484-1`)

| Metric | Vivado `2026.1` Post-Impl (Full SoC w/ PS7 + DMA + GPIO + IP) | Yosys `0.71+140` `synth_xilinx` (Standalone `ps4_bitserial_top`) |
|---|---|---|
| **Slice LUTs** | `2,879 / 53,200 (5.41%)` | `2,014 / 53,200` |
| **Slice Registers (FFs)** | `2,701 / 106,400 (2.54%)` | `805 / 106,400` |
| **Block RAM (`36Kb` eq.)** | `24.5 / 140 (17.5%)` | `9 RAMB36 + 11 RAMB18` |
| **DSP48E1 Slices** | **`0 / 220 (0.0%)`** | **`0`** |
| **Inferred Latches** | **`0`** | **`0`** |
| **WNS / TNS / WHS @ `100 MHz`** | **`+1.413 ns` / `0.0 ns` / `+0.030 ns`** | `n/a` (timing via Vivado STA) |
| **Achieved PL `Fmax`** | **`116.46 MHz`** | `n/a` |
| **On-Chip Power (`reports/power.rpt`)** | `1.757 W` total (`1.539 W` PS7 + `0.071 W` PL dyn + `0.147 W` static; Confidence: Low) | `n/a` |

### MAC-Free Bit-Serial (`P=16`) vs. Parallel MAC Baselines (Vivado OOC & Yosys)

| Design (`P = 16` Parallel PEs) | Yosys LUTs | Yosys DSP48E1 | Vivado OOC LUTs | Vivado OOC FFs | Vivado OOC DSP48E1 | Vivado OOC Dynamic Power / `Fmax` |
|---|---|---|---|---|---|---|
| **Bit-Serial PE Array (Ours)** | `866` | **`0`** | **`578`** | `416` | **`0`** | **`0.007 W`** / `299.76 MHz` |
| **Conventional MAC (`FORCE_LUT=1`)** | `2,653` | `0` | `1,537` (**`2.66x`** larger) | `416` | `0` | `0.021 W` (**`3.0x`** power) / `366.84 MHz` |
| **Conventional MAC (`FORCE_LUT=0`, DSP)** | `2` | `16` | `37` | `0` | `16` *(rule violation)* | `0.018 W` / `n/a` (`0` slice FFs) |

### Complete Test Cases, Verification & Benchmark Suite (`100% PASS`)

| Suite / Test Target | Tool / Host | Coverage / Scope | Observed Result / Latency | Status |
|---|---|---|---|---|
| **`mod1_serializer_bram`** | Icarus Verilog `12.0` | 32b AXI-Stream RX, `TVALID`/`TREADY` stalls, 8b/4b weights | `0.76s` (`tb/build/tb_mod1.vcd`, `0` mismatches) | ✅ **PASS** |
| **`mod2_pe_array`** | Icarus Verilog `12.0` | `16` PEs, FC1 signed & FC2 unsigned, `+/-9.19M` worst-case | `1.51s` (`tb/build/tb_mod2.vcd`, `0` mismatches) | ✅ **PASS** |
| **`mod3_precision_ctrl`** | Icarus Verilog `12.0` | `SW0` start latch, mid-flight lock, `19,106` vs `9,874` cyc (`1.935x`) | `0.65s` (`tb/build/tb_mod3.vcd`, `0` mismatches) | ✅ **PASS** |
| **`mod4_post_proc_argmax`** | Icarus Verilog `12.0` | 26b bias, ReLU, `>>>` shift, saturation, `ArgMax` tie-break | `0.06s` (`tb/build/tb_mod4.vcd`, `0` mismatches) | ✅ **PASS** |
| **`mod5_axi_demo_if`** | Icarus Verilog `12.0` | AXI4-Lite skewed `AW/W`, `0-DSP` flag, `CYC_4B`/`8B`, LEDs | `0.03s` (`tb/build/tb_mod5.vcd`, `0` mismatches) | ✅ **PASS** |
| **`sys_vcd_1` & `sys_iverilog_20`** | Icarus Verilog `12.0` | End-to-end SoC `N=1` VCD + `N=20` both modes | `2.60s` / `32.23s` (`20/20`, `100%` bit-exact) | ✅ **PASS** |
| **`verilator_2947_full`** | Verilator `5.055` | Full UCI HAR test set (`2,947 x 2 = 5,894` inferences) | `85.05s` build, `12.91s` sim (`8b: 94.88%`, `4b: 95.22%`, **`0` mismatches**) | ✅ **PASS** |
| **`xsim_20`** | Vivado `2026.1` `xsim` | Full system regression in Xilinx simulator (`N=20` both modes) | `31.74s` (`20/20`, `19,106` / `9,874` cyc, `1.935x`) | ✅ **PASS** |
| **`post_impl_timing_sim`** | Vivado Routed SDF @ `100 MHz` | Gate-level timing simulation on routed netlist | `0` X-states (`29,030` checks; note: `97 $hold` OOC `RAMB18E1` warnings) | ✅ **PASS** |
| **`c_standalone_bench`** | Host `GCC -O2` (`C99`) | Standalone pure integer C reference (`N=300 x 50` reps) | `12.9502 us` (`8b`) / `10.1975 us` (`4b`), `0/300` mismatch | ✅ **PASS** |
| **`hil_test.py` (`COM14`)** | Physical ZedBoard (`BOOT.BIN`) | `50/50` bit-exact + `300`-sweep + ARM Global Timer | `ARM 232.7/232.9 us`, `PL 191.0/98.7 us`, `DSP=0` (`0` mismatches) | ✅ **PASS** |
| **`pytest` (`5` suites, `14` tests)** | Python `3.13.7` | Number consistency, 30-Q RAG eval, golden `2,947x2`, mock HIL, end-to-end | `14/14` in `17.96s` | ✅ **PASS** |
| **`test_vercel_local.mjs`** | WSL Chromium Playwright | `2,947x2` `/api/infer` (`0` mismatch), `24` images, WebSerial, `390px` mobile | `errs: 0`, `brokenImgs: 0`, `mobile_390px: PASS` | ✅ **PASS** |

### Vitis Unified IDE `2026.1` Components & Hardware Links (`C:\ps4_vitis_all_ws`)

| Vitis Component | Opt. | Hardware Link / Role Covered | `.text` (B) | Total `dec` (B) | `.elf` Size (B) |
|---|---|---|---|---|---|
| `fsbl` | Default | First Stage Boot Loader (`Zynq PS7` init + `.bit` loader) | `90,941` | `176,285` | `581,812` |
| `ps_only_bench` | `-O2` | Just PS Alone: ARM Cortex-A9 `-O2` C MLP benchmark (Zero PL/DMA) | `440,385` | `464,849` | `584,556` |
| `pl_only_bench` | `-O2` | Just PL Alone: `ps4_core_0` FPGA accelerator benchmark (Zero ARM math) | `371,433` | `396,485` | `629,080` |
| `conn_periph_bench` | `-O2` | All Peripherals: `AXI4-Lite`, `AXI-DMA HP0`, `AXI-GPIO`, DDR3, UART1, Global Timer | `371,793` | `396,845` | `630,432` |
| `all_benchmarks_suite` | `-O2` | All-in-One Suite: Conn Check -> Just PS -> Just PL -> Whole System on UART | `446,593` | `471,645` | `635,592` |
| `ps4_demo_app` | `-O2` | Production SD `release/BOOT.BIN`: Live `SW[7:0]` / `BTN[4:0]` / `LD[7:0]` / WebSerial `@JSON` | `458,985` | `488,781` | `686,220` |

---

## Visual Proof Gallery (Vivado 2026.1, Architecture, Waveforms & ZedBoard)

### 1. Architecture & Zynq-7000 Vivado Block Design

| 5-Module Bit-Serial PL Architecture & PS Boundary | Vivado `ps4_system` Block Design (`Zynq PS` + `AXI-DMA` + `ps4_core_0`) |
| :---: | :---: |
| ![5-Module Bit-Serial PL Architecture Block Diagram](docs/block_diagram.png) | ![Vivado Block Design ps4_system](docs/screenshots/15_vivado_block_design_ps4_system.png) |

### 2. Vivado 2026.1 Hardware Gate Proofs (`0 DSP48E1`, `+1.413 ns` WNS, Power)

| Combined Proof: `0 / 220` DSP48E1 + `WNS = +1.413 ns` @ `100 MHz` | Routed `XC7Z020` Floorplan & Setup / Hold Timing Summary |
| :---: | :---: |
| ![Vivado Combined DSP 0 and Timing Closure Proof](docs/screenshots/18_vivado_dsp0_and_timing_combined.png) | ![Vivado Implemented Floorplan and Timing +1.413 ns](docs/screenshots/16_vivado_impl_device_timing_1413ns.png) |

| Synthesis Utilization Report (`DSPs: 0 / 220`) | Hierarchical Power Report (`1.757 W` Total, `0.071 W` PL Dynamic) |
| :---: | :---: |
| ![Vivado Synthesis Utilization 0 DSP48E1](docs/screenshots/17_vivado_synth_dsp0_reports.png) | ![Vivado Power Summary 1.757 W](docs/screenshots/19_vivado_power_summary_1757w.png) |

| Vitis Unified IDE `2026.1` Standalone Benchmarks Workspace (`-O2`) | Live JTAG Hardware Manager Programmed (`xc7z020_1`) |
| :---: | :---: |
| ![Vitis 2026.1 Benchmarks Workspace](docs/screenshots/21_vitis_2026_1_benchmarks_workspace.png) | ![Vivado Hardware Manager Programmed](docs/screenshots/20_vivado_hw_manager_programmed.png) |

| Live ZedBoard `all_benchmarks_suite` (`COM14`, `N=300`) | Vitis `2026.1` Bootgen (`all_benchmarks_suite/BOOT.bin`) |
| :---: | :---: |
| ![Live ZedBoard All-In-One Benchmark Suite COM14](docs/board_evidence/17_zedboard_all_benchmarks_suite_live_com14.png) | ![Vitis 2026.1 Bootgen Success](docs/screenshots/22_vitis_bootgen_all_benchmarks_suite_ok.png) |

| Full Simulation Pass (`Icarus` + `Verilator 2,947x2` + `XSim`) | Vivado `0-DSP` / `use_dsp="no"` / `Utilization` Check |
| :---: | :---: |
| ![Full Simulation Suite Pass](docs/screenshots/23_full_sim_suite_iverilog_verilator_xsim_pass.png) | ![Vivado 0-DSP and Utilization Proof](docs/screenshots/24_powershell_dsp0_usedsp_and_util_proof.png) |

<details>
<summary>Timing (<code>WNS +1.413 ns</code>) &amp; Power (<code>1.757 W</code>) CLI Verification Screenshot</summary>

![Vivado Timing Summary and Power CLI Proof](docs/screenshots/25_powershell_timing_wns_and_power_proof.png)

</details>

> Full isolated **PS**, **PL**, and **C** instructions & Vitis ELF sizes: [`docs/VITIS_PS_PL_C_BENCHMARKS.md`](docs/VITIS_PS_PL_C_BENCHMARKS.md)

### 3. Quantitative Benchmarks & Cycle-Accurate Waveforms

| Golden & RTL Accuracy (`N = 2,947` UCI HAR) | 4-bit vs 8-bit Cycles & `16-PE` LUT Area Comparison |
| :---: | :---: |
| ![UCI HAR Accuracy Float32 W8A8 W4A4](docs/charts/bench_accuracy.png) | ![4-bit vs 8-bit Cycles and LUT Area Comparison](docs/charts/bench_cycles_and_area.png) |

| Vivado `xsim` Behavioral Waveform Overview | Live `8-bit` (`19,106` cyc) -> `4-bit` (`9,874` cyc) Mode Transition |
| :---: | :---: |
| ![Vivado xsim Waveform Overview](docs/waveforms/vivado_xsim_overview.png) | ![Vivado xsim Dynamic Mode Transition Zoom](docs/waveforms/vivado_xsim_zoom_transition.png) |

<details>
<summary><strong>More Waveform Captures (`GTKWave` / `xsim` Zoom Views)</strong></summary>

| `4-bit` vs `8-bit` Cycle Comparison Plot | Bit-Plane & Accumulator Zoom Detail |
| :---: | :---: |
| ![4-bit vs 8-bit Waveform Plot](docs/waveforms/waveform_4b_vs_8b.png) | ![Waveform Zoom Detail](docs/waveforms/waveform_zoom_detail.png) |

| `xsim` Zoomed 2x Mode Transition (`Vivado GUI`) | `xsim` Behavioral Simulation Log Pass (`Wrapper`) |
| :---: | :---: |
| ![Vivado xsim Zoomed 2x Transition](docs/screenshots/14_vivado_xsim_zoomed_2x_transition.png) | ![Vivado Behavioral Simulation Pass](docs/screenshots/03_vivado_behav_sim_wrapper_bitstream_ok.png) |

</details>

### 4. Physical Digilent ZedBoard & Live UART Hardware Proof

| Close-Up: `POWER`, Blue `DONE`, `LD7` (`0 DSP`) & Status LEDs | Vivado Hardware Manager (`xc7z020_1` Programmed) |
| :---: | :---: |
| ![ZedBoard Close-Up LEDs DONE and Power](docs/board_evidence/11_zedboard_closeup_leds_done_power.jpg) | ![Vivado Hardware Manager Programmed](docs/screenshots/20_vivado_hw_manager_programmed.png) |

| UART Console: `50`-Vector Burst & `300`-Vector Sweep `PASS` | Live Hardware `SW0` Flip (`19,106` <-> `9,874` Cycles) |
| :---: | :---: |
| ![UART HIL 50-Vector Burst and 300-Vector Sweep Pass](docs/board_evidence/06_hil_50vectors_300sweep_pass.png) | ![UART SW0 4b vs 8b Live Switch Toggle](docs/board_evidence/08_uart_sw0_4b_vs_8b_toggle.png) |

### 5. All 6 UCI HAR Activity Classes Captured Live on ZedBoard

| `Standing` (`4b`, `9,874` cyc) | `Walking Downstairs` (`4b`, `9,874` cyc) | `Laying` (`4b`, `9,874` cyc) |
| :---: | :---: | :---: |
| ![Standing 4b Live Capture](docs/board_evidence/capture_01_standing_4b_9874cyc.png) | ![Walking Downstairs 4b Live Capture](docs/board_evidence/capture_02_walking_downstairs_4b_9874cyc.png) | ![Laying 4b Live Capture](docs/board_evidence/capture_03_laying_4b_9874cyc.png) |

| `Walking Upstairs` (`8b`, `19,106` cyc) | `Sitting` (`8b`, `19,106` cyc) | `Walking` (`4b`, `9,874` cyc) |
| :---: | :---: | :---: |
| ![Walking Upstairs 8b Live Capture](docs/board_evidence/capture_04_walking_upstairs_8b_19106cyc.png) | ![Sitting 8b Live Capture](docs/board_evidence/capture_05_sitting_8b_19106cyc.png) | ![Walking 4b Live Capture](docs/board_evidence/capture_06_walking_4b_9874cyc.png) |

### 6. Live Hardware Logic & Physical Switch Map (`SW[7:0]` -> All 6 Processes)

Flipping any ZedBoard slide switch triggers the complete PS -> PL hardware loop with zero manual commands required:

1. **PS GPIO Latch (`sw/main.c`):** Reads debounced `SW[7:0]`, selects UCI HAR vector **`idx = 2 * SW[7:1]`** + precision **`SW0`** (`0` = 4-bit, `1` = 8-bit).
2. **AXI-DMA Burst (`0x4040_0000`):** Flushes ARM D-cache and streams all `561` signed `int8` features via `AXI4-Stream` into the PL.
3. **5-Module PL Engine (`ps4_core_0` @ `100 MHz`, `0 DSP48E1`):** Bit-plane serializer (`M1`) -> `16` shift-and-add PEs (`M2`) -> `SW0` precision controller (`M3`) -> bias/ReLU/shift/ArgMax (`M4`).
4. **Live Output (`M5`):** Latches class & cycle count into `AXI4-Lite` (`0x4000_0000`), illuminates **`LD[7:0]`** (`LD7=0DSP`, `LD4=OK`, `LD3=8b`, `LD2..0=class`), and emits `@JSON` telemetry to update the Hologram, Logits, LEDs, Switches, and Terminal on [ps4-judge-rag.vercel.app](https://ps4-judge-rag.vercel.app).

| # | Activity (Process) | Class | Flip These Switches UP (`rest OFF`) | `SW[7:1]` (`idx = 2*n`) | `LD2 LD1 LD0` | Precision (`4b` / `8b`) |
|---|---|---|---|---|---|---|
| **1** | **Standing** | `4` | *(None — All OFF)* | `0` (`#000`) | `1 0 0` | Pass / Pass |
| **2** | **Sitting** | `3` | **`SW5 + SW1`** | `17` (`#034`) | `0 1 1` | Pass / Pass |
| **3** | **Laying** | `5` | **`SW6`** | `32` (`#064`) | `1 0 1` | Pass / Pass |
| **4** | **Walking** | `0` | **`SW6 + SW4`** | `40` (`#080`) | `0 0 0` | Pass / Pass |
| **5** | **Walking Downstairs** | `2` | **`SW7`** | `64` (`#128`) | `0 1 0` | Pass / Pass |
| **6** | **Walking Upstairs** | `1` | **`SW7 + SW3`** | `68` (`#136`) | `0 0 1` | Pass / Pass |

- **`SW0` Precision Toggle:** DOWN (`0`) = `4-bit W4A4` (`9,874` cyc, `98.74 us`, `LD3=0`) · UP (`1`) = `8-bit W8A8` (`19,106` cyc, `191.06 us`, `LD3=1`, `1.935x` gap). Full step-by-step details & pushbuttons: [09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md).

<details>
<summary><strong>More Board Setup Photos & WebSerial / UART Captures (`02`–`04`, `07`, `09`)</strong></summary>

| Switches, Buttons & `VADJ` Jumper | `MIO` SD / JTAG Boot Jumpers (`J17`) |
| :---: | :---: |
| ![ZedBoard Switches and VADJ](docs/board_evidence/02_zedboard_switches_buttons_vadj.jpg) | ![ZedBoard MIO Jumpers and J17 PROG](docs/board_evidence/03_zedboard_mio_jumpers_j17_prog.jpg) |

| Bench Wiring (`ZedBoard` + Laptop USB) | Live GPIO / Switch JSON Telemetry | WebSerial `COM14` Port Picker |
| :---: | :---: | :---: |
| ![ZedBoard Bench Wiring](docs/board_evidence/04_zedboard_laptop_bench_wiring.jpg) | ![UART GPIO Switch JSON Stream](docs/board_evidence/07_uart_gpio_sw_json_stream.png) | ![WebSerial COM14 Port Picker](docs/board_evidence/09_webserial_port_picker_com14.png) |

</details>

---

## Judge Fast-Track Repository Guide (`00`–`13`)

Every hackathon rubric item, architectural detail, and verification proof lives in clear top-level files:

| File | What Judges Verify Inside |
|---|---|
| [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md) | 60-second executive summary, rubric tick table, and key numbers |
| [`01_PROBLEM_STATEMENT_COMPLIANCE.md`](01_PROBLEM_STATEMENT_COMPLIANCE.md) | Line-by-line mapping to every PDF rule, Review 1/2/3 rubric, and PS 4 expected outcome |
| [`02_ARCHITECTURE_AND_5_MODULES.md`](02_ARCHITECTURE_AND_5_MODULES.md) | Block diagram, `P=16` bit-serial array, `26`-bit accumulators, AXI4-Stream / AXI4-Lite map, and all 5 PL RTL modules |
| [`03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md`](03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md) | Exact input format (`561` signed `int8`), power-of-two shift quantization, DMA frame packing, and UART JSON protocol |
| [`04_GOLDEN_MODEL_AND_ACCURACY.md`](04_GOLDEN_MODEL_AND_ACCURACY.md) | Power-of-two QAT training, pure-integer bit-serial Python reference, and `26`-bit signed overflow proof |
| [`05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md`](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md) | `0 / 220` DSP48E1 proof across Vivado & Yosys, `(* use_dsp = "no" *)`, and RTL operator audit |
| [`06_VERIFICATION_AND_WAVEFORMS.md`](06_VERIFICATION_AND_WAVEFORMS.md) | 5 module unit TBs, AXI backpressure tests, `2,947 x 2` Verilator parity, post-impl SDF sim, and waveform analysis |
| [`07_VIVADO_UTILIZATION_TIMING_POWER.md`](07_VIVADO_UTILIZATION_TIMING_POWER.md) | Full SoC LUT/FF/BRAM/DSP utilization, `WNS +1.413 ns` (`116.46 MHz` Fmax), `0` latches, and hierarchical power |
| [`08_BENCHMARKS_AND_MAC_COMPARISON.md`](08_BENCHMARKS_AND_MAC_COMPARISON.md) | OOC 16-PE comparison against LUT-MAC & DSP-MAC, plus cycle/latency breakdown |
| [`09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md`](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | ZedBoard hardware bring-up, `SW0`/`SW7..1`/button functions, LED map, live `COM14` captures, and uncalibrated timer note |
| [`10_LIMITATIONS_AND_HONEST_TRADEOFFS.md`](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md) | Honest disclosure: `1.935x` e2e cycle ratio (`562`-cyc RX), vectorless power, `83.33%` (`10/12`) software-only phone IMU path, timer calibration |
| [`11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md`](11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md) | Concise Q&A answers and full forms of every hardware/ML acronym |
| [`12_PS_PL_PARTITION_AND_TEAM_PLAN.md`](12_PS_PL_PARTITION_AND_TEAM_PLAN.md) | Strict ARM PS vs PL boundary and 2-member execution split |
| [`13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`](13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md) | One-command Make targets, Python/Vivado reproduction steps, and `release/` bitstream/firmware hashes |

---

## Repository Layout & Companion Apps

```text
ps4-bitserial/
├── rtl/                  # 5 mandatory PL modules + ps4_bitserial_top.v + OOC MAC reference core
├── tb/                   # Self-checking module testbenches + full 2,947-vector Verilator & xsim suites + vectors/
├── golden/               # UCI HAR loader, power-of-two QAT training, bit-exact integer reference, pytest checks
├── vivado/               # Non-GUI Tcl scripts (project, block design, synth/impl gates, OOC sweep, Digilent XDC)
├── sw/                   # Bare-metal ARM C firmware (DMA, AXI4-Lite driver, -O2 C baseline, UART JSON protocol)
├── release/              # Ready-to-run ZedBoard binaries (BOOT.BIN, ps4_system_wrapper.bit/.xsa, ps4_demo_app.elf)
├── proofs/               # Dedicated per-rule & per-rubric markdown proofs + CSV/JSON machine evidence
├── reports/              # Real Vivado utilization, timing, power, DRC, Yosys summary, sim logs & IMU validation
├── docs/                 # Diagrams, charts, waveforms, Vivado GUI screenshots, ZedBoard photos, 7-slide PPTX
├── judge_rag/            # Deployed Vercel app (https://ps4-judge-rag.vercel.app) — Hologram, Terminal, WebSerial, /api/infer, Judge RAG
├── app/                  # Local interactive Next.js + Verilator workbench for running local RTL simulations
├── tools/                # gen_site_data.py, gen_final_report.py, hil_test.py, deploy_zedboard.py
└── tests/                # Automated number-consistency, API parity, WebSerial/IMU, and 30-question RAG eval suites
```

- **`app/` vs `judge_rag/`:** [`judge_rag/`](judge_rag/) is the **deployed Vercel application** (`https://ps4-judge-rag.vercel.app`) serving the live Kinetic Activity Hologram, Hardware Terminal, WebSerial ZedBoard hardware workbench, calibrated `/api/infer` bit-serial API, and grounded Judge Q&A RAG engine backed by [`public/data/metrics.json`](judge_rag/public/data/metrics.json). [`app/`](app/) is a companion **local Verilator developer studio** for stepping local RTL simulations.

---

## Reproduce in One Command

```bash
pip install -r requirements.txt
make golden        # UCI HAR dataset + W8A8/W4A4 QAT + integer reference + 26b overflow proof + vectors
make sim           # 5/5 module unit TBs + AXI backpressure + Verilator 2,947 x 2 bit-exact + SDF checks
make synth         # Yosys synth_xilinx check (0 DSP48E1, 0 latches)
make site-data     # Rebuild single-source public/data/metrics.json from reports/ and golden/
make test-site     # Run number-consistency, RAG eval, protocol & API parity test suites
make hil           # Interactive ZedBoard hardware-in-the-loop test on serial UART (--mock for offline)
```

> License: [MIT](LICENSE) · Ground-truth paper: [`PS4_ZedRush_Final_Report.pdf`](PS4_ZedRush_Final_Report.pdf) · Environment & tool versions: [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md)
