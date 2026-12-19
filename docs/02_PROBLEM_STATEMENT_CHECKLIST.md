# Problem Statement & Rubric Checklist — PS 4

> **What is this file?** A line-by-line audit of every platform mandate, engineering rule, PS 4 requirement, and Review 1/2/3 rubric item from `Zed_Rush_Problem_Statements.pdf`, showing exact status and evidence files.

---

## 1. Platform Mandate & Mandatory Engineering Rules (PDF Pages 1–2)

| Requirement (`Zed_Rush_Problem_Statements.pdf`) | Status | Evidence Files & Measured Verification |
|---|---|---|
| **Platform Mandate:** Strictly Digilent ZedBoard (`Zynq-7000 XC7Z020-CLG484-1`) + standard laptop; no external sensors, cameras, FMC cards, or secondary FPGA boards | **DONE** | `vivado/tcl/build_bd_and_impl.tcl` (`xc7z020clg484-1`), `vivado/xdc/zedboard_ps4.xdc`. *(Note: Phone Motion in the web UI is explicitly labeled as a software-side demo input only, not part of the ZedBoard hardware path.)* |
| **Rule 1 — True PS–PL Co-Design:** ARM **PS** (`Processing System`) handles only data loading (`SD`/`UART` [`Universal Asynchronous Receiver-Transmitter`]), **AXI-DMA** (`Advanced eXtensible Interface Direct Memory Access`) / **AXI4-Lite** orchestration, live demo output, and unaccelerated C baseline; all 5 core modules run in **PL** (`Programmable Logic`) | **DONE** | All 5 modules in `rtl/*.v` (`ps4_bitserial_top.v`); ARM orchestration & scalar C baseline in `sw/main.c` (`sw/build/ps4_demo_app.elf`). |
| **Rule 2 — Verification First:** Every core PL module verified with self-checking testbenches against a Python/C golden reference before bitstream deployment | **DONE** | `golden/bitserial_ref.py`, `tb/tb_mod1_serializer_bram.v`..`tb_mod5_axi_demo_if.v`, `tb/tb_ps4_system.v`, `tb/verilator_main.cpp`, `reports/sim_results.json` (`0` mismatches across `2,947 x 2` samples). |
| **Rule 3 — Timing Closure:** Final Vivado implementation targets `100 MHz` PL clock with **WNS** (`Worst Negative Slack`) `>= 0 ns` and zero unintended latches | **DONE** | `reports/vivado_timing_summary.rpt` & `reports/vivado_metrics.json`: **`WNS = +0.439 ns`**, **`TNS = 0.000 ns`** (`Total Negative Slack`), **`WHS = +0.037 ns`** (`Worst Hold Slack`), **`Fmax = 104.59 MHz`** (`Maximum Clock Frequency`); `0` latches in `reports/vivado_impl_utilization.rpt` and `reports/yosys_synth_summary.json`. |
| **Rule 4 — Benchmarking:** Report **LUT** (`Look-Up Table`), **FF** (`Flip-Flop`), **BRAM** (`Block Random-Access Memory`), and **DSP48** (`DSP48E1`) percentages, `Fmax`/`WNS`, and measured PL vs. ARM speedup | **PARTIAL / PENDING-ON-BOARD** | Utilization (`5.42%` LUT, `2.55%` FF, `17.14%` BRAM36, `0.00%` DSP48) and `WNS`/`Fmax` are **DONE** (`reports/vivado_metrics.json`, `reports/BENCHMARKS.md`). Live **PL vs. ARM Cortex-A9** latency speedup is **PENDING-ON-BOARD** until captured on physical ZedBoard over `USB-UART`. |

---

## 2. PS 4: MAC-Free Bit-Serial Neural Computation Engine Requirements (PDF Pages 3–4)

| PS 4 Requirement | Status | Evidence Files & Notes |
|---|---|---|
| **Objective:** Area-optimized inference accelerator using `0` **DSP48E1** slices and zero hardware multipliers (`*`), bit-serial shift-and-add, runtime precision scaling | **DONE** | `rtl/bit_serial_pe_array.v` (`(* use_dsp = "no" *)`, zero `*` anywhere in `rtl/`), `reports/dsp_check.txt`, `reports/vivado_impl_utilization.rpt` (`0 / 220` DSP48), `reports/yosys_synth_summary.json` (`0` DSP48E1). |
| **PS Role:** Load 4-bit/8-bit quantized weights/vectors over AXI-DMA (`0x40400000`), expose live results, run ARM C baseline | **DONE (SW Built)** / **PENDING-ON-BOARD (Live Run)** | `sw/main.c`, `sw/model_data.h`, `sw/build/ps4_demo_app.elf` (`662,648` B), `sw/build/BOOT.BIN` (`4,639,068` B). Physical board run awaits lab hardware. |
| **PL Module 1:** Bit-plane serializer and weight/activation BRAM controller (**LSB**-first [`Least Significant Bit`]) | **DONE** | `rtl/bit_serial_serializer_bram.v`, verified by `tb/tb_mod1_serializer_bram.v` (with `TVALID`/`TREADY` stalls). |
| **PL Module 2:** **MAC**-free (`Multiply-Accumulate`) bit-serial **PE** (`Processing Element`) array using only LUTs, FFs, and adders | **DONE** | `rtl/bit_serial_pe_array.v` (`16` PEs, `26-bit` signed accumulators), verified by `tb/tb_mod2_pe_array.v`. |
| **PL Module 3:** Dynamic bit-precision controller switching 4-bit fast vs. 8-bit high-accuracy via slide switch `SW0` | **DONE** | `rtl/precision_ctrl_fsm.v` (`2-FF` synchronized `SW0`), verified by `tb/tb_mod3_precision_ctrl.v`. |
| **PL Module 4:** Hardware **ReLU** (`Rectified Linear Unit`), quantized shift-scaling, and **ArgMax** (`Argument of the Maximum`) classifier | **DONE** | `rtl/post_proc_argmax.v`, verified by `tb/tb_mod4_post_proc_argmax.v`. |
| **PL Module 5:** Live demo precision vs. latency interface reporting predictions, cycles, accuracy, and `0 DSP48` verification | **DONE** | `rtl/axi_demo_if.v` (`0x40000000` registers + `LD[7:0]` LEDs), verified by `tb/tb_mod5_axi_demo_if.v`. |
| **Dataset:** **UCI HAR** (`561`-feature vectors, `7,352` train / `2,947` test, `6` classes) | **DONE** | `golden/dataset.py`, `golden/train_quantize.py`, `golden/results.json` (`W8A8` `94.88%`, `W4A4` `95.22%`, Float32 `94.67%`). |
| **Expected Outcome — Functional:** Synthesis confirms `0 DSP48E1`; inference bit-exact to Python fixed-point reference | **DONE** | `reports/vivado_impl_utilization.rpt` (`0/220` DSP48), `reports/sim_results.json` (`0 / 5,894` mismatches on Verilator `2,947 x 2`). |
| **Expected Outcome — Performance:** `~2x` cycle reduction (8-bit -> 4-bit), LUT area & power vs. standard MAC, and PL vs. ARM speedup | **DONE (Cycles, Area, Power)** / **PENDING-ON-BOARD (ARM Speedup)** | `18,544` vs `9,312` cycles = **`1.991x`**; Vivado OOC PE16 **`578`** LUTs / **`0.007 W`** vs LUT-MAC **`1,537`** LUTs / **`0.021 W`** (`2.66x` smaller, `3.00x` lower dyn power). ARM speedup pending physical ZedBoard capture. |
| **Expected Outcome — Demo:** Live interface showing predictions, cycles, accuracy, and `0 DSP48` status as judges toggle precision | **DONE (Sim + Studio + Mock HIL)** / **PENDING-ON-BOARD (ZedBoard)** | `app/server.py`, `judge_rag/` (`https://ps4-judge-rag.vercel.app`), `sw/build/BOOT.BIN`, `sw/deploy_zedboard.py`, `docs/10_HARDWARE_BRINGUP.md`. |

---

## 3. Evaluation Rubrics (Reviews 1, 2 & 3 — PDF Page 5)

| Review & Criterion | Max Marks | Status | Evidence Files |
|---|---:|:---:|---|
| **Review 1 (15 Marks):** 5-module decomposition & bit widths | 5 | **DONE** | `docs/03_ARCHITECTURE.md`, `docs/ARCHITECTURE.md`, `docs/block_diagram.png` |
| **Review 1:** Golden model & dataset preparation | 4 | **DONE** | `golden/dataset.py`, `golden/bitserial_ref.py`, `golden/results.json`, `golden/test_golden.py` |
| **Review 1:** PS–PL partitioning & team plan | 3 | **DONE** | `docs/05_PS_PL_PARTITION.md`, `docs/06_TEAM_PLAN.md`, `docs/partition_and_plan.md` |
| **Review 1:** Early bring-up (Vivado + Mod 1 RTL skeleton) | 3 | **DONE** | `rtl/bit_serial_serializer_bram.v`, `vivado/tcl/build_bd_and_impl.tcl`, `reports/mod1_sim.log` |
| **Review 2 (25 Marks):** Simulation & testbench verification (`>= 3/5` modules + `TVALID`/`TREADY`) | 8 | **DONE (5/5 + System)** | `tb/tb_mod1..5`, `tb/tb_ps4_system.v`, `tb/verilator_main.cpp`, `reports/sim_results.json` |
| **Review 2:** RTL quality & coding discipline (sync resets, `0` latches, BRAM/0-DSP48) | 6 | **DONE** | `rtl/*.v`, `reports/dsp_check.txt`, `reports/yosys_synth_summary.json`, `reports/vivado_impl_utilization.rpt` |
| **Review 2:** Synthesis & resource check (fits `XC7Z020`, no timing/reset blockers) | 5 | **DONE** | `reports/vivado_impl_utilization.rpt` (`5.42%` LUT), `reports/vivado_timing_summary.rpt` (`WNS +0.439 ns`) |
| **Review 2:** PS–PL integration (Custom IP in BD + clear live demo path) | 6 | **DONE** | `vivado/tcl/package_ip.tcl`, `vivado/tcl/build_bd_and_impl.tcl`, `reports/ps4_system_wrapper.bit`, `sw/build/BOOT.BIN`, `app/server.py` |
| **Review 3 (60 Marks):** Hardware completeness & `100 MHz` timing (`WNS >= 0 ns`) | 14 | **DONE** | All 5 modules in `rtl/ps4_bitserial_top.v`, `reports/ps4_system_wrapper.bit`, `WNS = +0.439 ns` |
| **Review 3:** Live ZedBoard interactive demo (crash-free, responds to judges) | 16 | **PENDING-ON-BOARD** | Ready on SD (`sw/build/BOOT.BIN`) & JTAG (`sw/deploy_zedboard.py`) + Web Serial / Studio (`app/server.py`, `judge_rag/`) |
| **Review 3:** Hardware vs. ARM benchmarks (utilization + measured latency/accuracy) | 12 | **PARTIAL / PENDING-ON-BOARD** | Utilization, simulation latency (`1.991x`), and accuracy (`94.88%` / `95.22%`) **DONE** (`docs/08_RESULTS_AND_BENCHMARKS.md`); live ARM C latency **PENDING-ON-BOARD** |
| **Review 3:** 7-slide technical PPT (`Problem -> Arch -> Waveforms -> Util -> Bench -> Trade-offs -> Demo`) | 10 | **DONE** | `docs/build_deck.py` -> `docs/PS4_BitSerial_ZedRush_Final.pptx` |
| **Review 3:** Technical Q&A & bottleneck analysis (DMA, quantization, clock domains, next steps) | 8 | **DONE** | `docs/09_JUDGE_QA.md`, `docs/QA_CHEATSHEET.md`, `docs/CYCLE_COUNT.md` |
