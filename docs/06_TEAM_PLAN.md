# Team Plan & Review Milestones

**What is this file?** This explains how our 2-person team divided the work across 3 workstreams and what was completed for each review.

Abbreviations used here: **PS** (Processing System, ARM CPU), **PL** (Programmable Logic, FPGA hardware), **RTL** (Register-Transfer Level, Verilog code), **TB** (Testbench, simulation test), **QAT** (Quantization-Aware Training), **HIL** (Hardware-in-the-Loop, real ZedBoard test), **UART** (Universal Asynchronous Receiver-Transmitter serial port), **DMA** (Direct Memory Access), **SoC** (System on Chip), **DSP48E1** (hardware multiplier slice), **WNS** (Worst Negative Slack), **OOC** (Out-of-Context single-module comparison).

## Team Members
1. **PRIYANRAJ J (`CCE25020`)** — Workstream 1 (ML model, quantization, ARM C software & UART).
2. **MAHADEVAN MS (`CCE25004`)** — Workstream 2 (RTL modules 1–3, verification testbenches, waveforms).
3. **Both together** — Workstream 3 (RTL modules 4–5, Vivado SoC build, website, pitch, physical ZedBoard demo).

## Three Workstreams

| Workstream | Owner | Key folders | Main deliverables |
|---|---|---|---|
| **WS1: AI Model & ARM Software** | PRIYANRAJ J (`CCE25020`) | `golden/`, `sw/` | UCI HAR loader, float32 + power-of-two QAT (`W8A8` `94.88%`, `W4A4` `95.22%`), exact Python reference, `26-bit` overflow proof, `sw/main.c` DMA + UART JSON firmware, `sw/model_data.h`. |
| **WS2: Core RTL & Verification** | MAHADEVAN MS (`CCE25004`) | `rtl/`, `tb/` | Modules 1–3 (`bit_serial_serializer_bram`, `bit_serial_pe_array`, `precision_ctrl_fsm`), `mac_baseline_ref.v`, `5` unit TBs, Icarus/XSim/Verilator `2,947 x 2` sims, Yosys `0 DSP` check. |
| **WS3: SoC, Timing & Live Demo** | Joint (`CCE25020` + `CCE25004`) | `vivado/`, `docs/`, `app/`, `judge_rag/` | Modules 4–5 (`post_proc_argmax`, `axi_demo_if`), Zynq7 block design, official ZedBoard pins (`zedboard_ps4.xdc`), Vivado `100 MHz` timing closure (`WNS +1.413 ns`), OOC MAC benchmarks, web workbench, Review 1–3 decks. |

## Milestone Status (19–20 Dec 2026)

| Milestone | Status | What is done vs. left |
|---|---|---|
| **Review 1 (15 Marks)** | **DONE** | 5-module diagram, golden model + `26-bit` proof, PS–PL split, team plan, early RTL + Vivado check (`docs/review1/`). |
| **Review 2 (25 Marks)** | **DONE** | All 5 module TBs + `2,947 x 2` Verilator sim (`0` mismatches), Vivado `0 DSP48E1` / `0` latch / `WNS +1.413 ns`, custom IP `ps4_core_0` routed in SoC (`reports/summary.json`). |
| **Review 3 (60 Marks)** | **READY (board capture pending)** | Automated gates, plain-language docs, `tools/hil_test.py`, and web demo are ready. Regenerate `.bit`/`.xsa`/`.elf`/`BOOT.BIN` on the lab PC and run physical ZedBoard capture (`docs/10_HARDWARE_BRINGUP.md`, `docs/RUN_ON_LAB_PC.md`). |

## Top 5 Risks & How We Handled Them
1. **Accidental DSP use:** Removed every `*` operator on data paths, added `(* use_dsp = "no" *)`, and added automated Vivado + Yosys fail gates (`0 / 220` DSP48E1 verified).
2. **4-bit accuracy drop:** Used power-of-two QAT with straight-through estimators, reaching `95.22%` on `W4A4` (`N = 2,947`).
3. **Dropped input beats:** Added explicit `TVALID`/`TREADY` unpacking and tested stalls in `tb_mod1_serializer_bram` and `tb_ps4_system`.
4. **100 MHz timing failure:** Split `post_proc_argmax` into 2 pipeline stages; closed timing at `WNS +1.413 ns` (`Fmax 116.46 MHz`).
5. **DMA cache bug on real board:** Aligned buffers and called `Xil_DCacheFlushRange` before starting AXI-DMA in `sw/main.c`. Physical verification awaits the ZedBoard.
