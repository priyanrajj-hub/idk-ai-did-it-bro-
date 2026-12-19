# Team Plan & Ownership — PS 4

> **What is this file?** Who owns each part of the project (`Priyanraj J` and `Mahadevan MS`), our 3 balanced workstreams, and the Review 1/2/3 schedule.

---

## 1. Team Ownership (`2` Members, `3` Workstreams)

**Team Name:** `IDK AI DID IT BRO` (Zed Rush, **DREAM** [`Designers of RISC-V Ecosystem for Architecture and Modularity`], Amrita Vishwa Vidyapeetham, Chennai)

| Team Member | Roll Number | Primary Ownership | Key Deliverables |
|---|---|---|---|
| **Priyanraj J** | `CCE25020` | **ML** (`Machine Learning`), Quantization, **PS** (`Processing System`) Firmware, Benchmarks & Web Studio | • **UCI HAR** (`University of California Irvine Human Activity Recognition`) loader, Float32 + power-of-two **QAT** (`Quantization-Aware Training`) (`W8A8` / `W4A4`) & Python bit-serial golden reference (`golden/`)<br>• Bare-metal **ARM** (`Advanced RISC Machine`) Cortex-A9 driver, **AXI-DMA** (`Direct Memory Access`) / **AXI4-Lite** software, **UART** (`Universal Asynchronous Receiver-Transmitter`) `@JSON` protocol, unaccelerated C baseline (`sw/`)<br>• Benchmarks, **PS 4 Edge AI Studio** (`app/`), Vercel demo + grounded Q&A (`judge_rag/`), and **HIL** (`Hardware-in-the-Loop`) harness |
| **Mahadevan MS** | `CCE25004` | **RTL** (`Register-Transfer Level`) Hardware Modules, Testbenches, Vivado Synthesis/Impl & Waveforms | • Core **PL** (`Programmable Logic`) Verilog modules (`rtl/bit_serial_serializer_bram.v`, `bit_serial_pe_array.v`, `precision_ctrl_fsm.v`, `post_proc_argmax.v`, `mac_baseline_ref.v`)<br>• Self-checking unit testbenches (`tb/tb_mod1..5`) + system testbench (`tb/tb_ps4_system.v`) + Verilator `2,947`-vector runner (`tb/`)<br>• Vivado **Tcl** (`Tool Command Language`) flow (`vivado/`), **0-DSP48E1** & `100 MHz` timing closure (`WNS = +0.439 ns` [`Worst Negative Slack`]), **VCD** (`Value Change Dump`) waveforms & `xsim` screenshots (`docs/waveforms/`, `docs/screenshots/`) |
| **Joint (`CCE25020` + `CCE25004`)** | — | Top-Level Integration, ZedBoard Bring-Up & Final Defense | • Module 5 (`rtl/axi_demo_if.v`) & top wrapper (`rtl/ps4_bitserial_top.v`)<br>• Physical Digilent ZedBoard bring-up (`SW0`, `BTN[4:0]`, `LD[7:0]`, live ARM vs. PL capture)<br>• Documentation (`docs/`), final report (`reports/FINAL_REPORT.md`), and 7-slide **PPT** (`PowerPoint` deck: `docs/PS4_BitSerial_ZedRush_Final.pptx`) |

---

## 2. Review Schedule & Milestone Tracker

| Review | Time & Evaluator | Weight | Key Goal | Status |
|---|---|---:|---|---|
| **Review 1: Ideation & Architecture** | 19 Dec, 1:30 PM (Judging Panel) | 15% | 5-module block diagram + bit widths, working golden model + vectors, PS–PL split & team plan, starter Vivado + Mod 1 RTL | **DONE** (`docs/review1/`, all 5 modules + full impl already built) |
| **Review 2: Mid-Point Technical Audit** | 19 Dec, 10:00 PM (Student Mentors) | 25% | `>= 3/5` modules verified with `TVALID`/`TREADY` stalls, sync resets & `0` latches & `0 DSP48E1`, fits `XC7Z020` (`5.42%` LUT), Custom IP in BD + demo path | **DONE** (5/5 unit TBs + `2,947x2` Verilator + `xsim` + `.bit` + `.xsa` + `.elf` + `BOOT.BIN` + Studio UI) |
| **Review 3: Final PPT & Live Demo** | 20 Dec, after 9:00 AM (Judging Panel) | 60% | `100 MHz` timing closed (`WNS >= 0 ns`), 7-slide PPT, technical Q&A, live ZedBoard interactive demo & measured PL vs. ARM speedup | **READY FOR BOARD** (Timing, PPT, docs, Q&A, mock HIL **DONE**; live ZedBoard ARM vs. PL UART capture **PENDING-ON-BOARD**) |
