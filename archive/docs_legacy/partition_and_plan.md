# PS–PL Partitioning, Task Split, Risks & Timeline — PS 4 (Rubric C)

**Problem Statement 4:** MAC-Free Bit-Serial Neural Computation Engine  
**Team:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`) — Team size: 2 members across 3 balanced workstreams  
**Target Platform:** Digilent ZedBoard (`xc7z020clg484-1`) + Laptop only

---

## 1. Two-Column PS vs. PL Partitioning

The PS–PL hardware boundary (shown visually by the dashed blue/green boxes in [block_diagram.png](block_diagram.png)) strictly isolates all neural network datapaths and control inside the Programmable Logic (PL), while restricting the dual-core ARM Cortex-A9 Processing System (PS) to orchestration, DMA transport, UART telemetry, and running the reference C baseline:

| ARM Cortex-A9 Processing System (PS) | Zynq-7000 Programmable Logic (PL @ 100 MHz, 0 DSP48E1) |
|---|---|
| **What runs here:** Bare-metal C driver (`sw/main.c`), DDR3 vector buffers (`sw/model_data.h`, optional SD/UART load), AXI-DMA MM2S configuration (`0x4040_0000`), AXI4-Lite polling (`0x4000_0000`), GPIO reads (`0x4120_0000`), Cortex-A9 Global Timer profiling (`XTime_GetTime`), live USB-UART benchmark table (`115200 8N1`), and the unaccelerated `int32` ARM C baseline MLP (`arm_baseline_infer`). | **What runs here:** All **5 mandatory PL modules** inside `ps4_bitserial_top`: (1) AXI-Stream slave input loader, weight/activation BRAMs & LSB-first bit-plane serializer (`bit_serial_serializer_bram`); (2) 16-PE MAC-free bit-serial shift-and-add/sub array (`bit_serial_pe_array`); (3) `SW0` 4b/8b dynamic precision controller & layer FSM (`precision_ctrl_fsm`); (4) 2-stage bias/ReLU/shift/saturate/ArgMax post-processor (`post_proc_argmax`); (5) AXI4-Lite telemetry slave & LED driver (`axi_demo_if`). |
| **Why on PS:** Flexible software initialization, DDR3 storage for 300+ test inputs, non-time-critical human UART formatting, and exact Cortex-A9 CPU timing of the scalar C reference baseline on the identical quantized inputs. | **Why on PL:** Exploits `P=16` parallel LUT carry-chain PEs, zero-cycle weight-BRAM reuse across `B=4/8` bit planes, deterministic cycle-accurate ~2x 4b-vs-8b scaling (`9,874` vs `19,106` E2E cycles = `1.935x` from first AXIS beat to `done_pulse`), hardware `SW0` mode control, and hard **0 DSP48E1** compliance. |

---

## 2. Three-Workstream Balanced Task Split (`PRIYANRAJ J — CCE25020`, `MAHADEVAN MS — CCE25004`)

| Workstream & Owner | Now -> 1:30 PM (Review 1: 15%) | 1:30 PM -> 10:00 PM (Review 2: 25%) | 10:00 PM -> 9:00 AM (Review 3: 60%) |
|---|---|---|---|
| **WS 1 (`PRIYANRAJ J — CCE25020`): Golden Model, Quantization & PS Software (`golden/`, `sw/`)** | **DONE:** UCI HAR download/split (`dataset.py`), float32 + power-of-two QAT (`W8A8` 94.88%, `W4A4` 95.22%), exact integer bit-serial ref, `26b` acc proof, `.mem`/`.coe` + 256+ vectors, `sw/model_data.h`, `pytest` suite (`test_golden.py`). | **DONE ahead of schedule:** Bare-metal `sw/main.c` DMA/AXI4-Lite driver + unaccelerated C baseline + Vitis 2026.1 ELF build (`sw/build/ps4_demo_app.elf`). | Hardware-in-the-loop UART capture (`sw/uart_capture.py`) on ZedBoard + live PL vs. ARM speedup table + Q&A support on quantization. |
| **WS 2 (`MAHADEVAN MS — CCE25004`): RTL Modules 1–3 & Core Verification (`rtl/`, `tb/`)** | **DONE:** `bit_serial_serializer_bram.v` (Mod 1 complete + unit TB PASS with AXI-Stream stalls), architecture diagram & bit-width spec (`docs/ARCHITECTURE.md`). | **DONE ahead of schedule:** Mod 2 (`bit_serial_pe_array`), Mod 3 (`precision_ctrl_fsm`), `mac_baseline_ref` + all 5 unit TBs + 2,947-sample x 2-mode Verilator verification (`0 mismatches`) + Yosys `DSP=0`. | Support final hardware board bring-up, VCD waveform polish (`docs/waveforms/*.png`), and trade-off analysis slides. |
| **WS 3 (Joint `CCE25020` + `CCE25004`): RTL Modules 4–5, Vivado SoC & Demo (`rtl/`, `vivado/`, `docs/`)** | **DONE:** Top-level hierarchy (`ps4_bitserial_top`), starter/full Vivado `xc7z020clg484-1` project (`ps4_zedboard.xpr`) synthesized with `0 DSP48E1` & `0 Latches`, Review 1 pack (`docs/review1/`). | **DONE:** Mod 4 (`post_proc_argmax`), Mod 5 (`axi_demo_if`), custom IP packaged in Zynq7 BD + official Digilent `Zedboard-Master.xdc`, `WNS = +1.413 ns @ 100 MHz`, `post_impl_timing_sim PASS`, bitstream + XSA + OOC MAC benchmarks. | Program `.bit` + `.elf` (`BOOT.BIN`) onto physical ZedBoard (`docs/HARDWARE_BRINGUP.md`), verify `SW0`/`BTNC`/`BTNU`/`LD[7:0]` live demo, run `tools/hil_test.py`, refresh live ARM speedup in final 7-slide PPT. |

---

## 3. Top 5 Project Risks & Mitigations

| # | Risk | Impact | Mitigation (Implemented & Verified) |
|---|---|---|---|
| 1 | **Accidental `DSP48E1` Inference by Vivado** | Immediate rule violation (`DSP48 != 0`). | Eliminated all `*` operators on data paths (LUT/case indexing only); added `(* use_dsp = "no" *)` on all adders/accumulators; automated Yosys + Vivado post-synth & post-impl gates abort if `DSP48 != 0` (**verified `0/220`**). |
| 2 | **Poor 4-bit (`W4A4`) Classification Accuracy** | Unusable 4-bit fast mode on `SW0=0`. | Trained with Straight-Through Estimator (STE) QAT in power-of-two integer shift space + per-layer scaling `(7,3)` -> achieved **`95.22%`** on full 2,947 UCI HAR test set (`W8A8` = `94.88%`). |
| 3 | **AXI4-Stream Backpressure / Dropped Beats** | Corrupt input vector causing wrong prediction or hang. | Implemented `s_axis_tready = rx_active && (rx_byte_cnt < 561)` sequential 4-byte FIFO unpacker in Mod 1; explicitly tested random/periodic `TVALID` & `TREADY` stalls in `tb_mod1_serializer_bram` and `tb_ps4_system` (`0` errors). |
| 4 | **Timing Failure at 100 MHz PL Clock** | Fails Review 3 timing mandate (`WNS < 0 ns`). | Inserted a balanced 2-stage pipeline inside `post_proc_argmax` (separating 27b bias add from shift+saturate+ArgMax) and registered BRAM outputs; achieved **`WNS = +1.413 ns`** (`Fmax = 116.46 MHz`) without lowering clock. |
| 5 | **ARM Bare-Metal AXI-DMA / Cache Coherency Bug** | Stale DDR3 data streamed to PL or DMA stall on board. | Aligned DMA buffer to `64B` cachelines; `sw/main.c` calls `Xil_DCacheFlushRange(..., 564)` before triggering MM2S transfer, resolves peripheral addresses directly from `xparameters.h` (`0x40400000` DMA, `0x40000000` Core), and polls `DMASR[1]` + `STATUS[1]`. |

---

## 4. 24-Hour Hackathon Timeline (19 Dec 10:00 AM – 20 Dec 9:00 AM)

| Time Window | Planned Milestone | Actual / Current Status |
|---|---|---|
| **10:00 – 11:00 AM** | Preflight tools, repo setup, UCI HAR download & golden float/W8A8/W4A4 training + vector export | **DONE** (`dataset`, QAT, `26b` proof, `.mem`/`.coe`, `model_data.h`) |
| **11:00 – 12:00 PM** | 5-module architecture, bit widths, Module 1 RTL + TB, Vivado synthesis & `0 DSP` verification | **DONE** (Full 5 modules + top synthesized; Vivado impl **`WNS=+1.413 ns`**, **`0 DSP`**) |
| **12:00 – 1:30 PM** | **Review 1 Polish & Defense:** `pytest` suite, `partition_and_plan.md`, `review1.pptx`, spoken pitch, GitHub push | **DONE** (15/15 Review 1 pack + full Phase 0–7 already ahead of schedule) |
| **1:30 – 4:00 PM** | Review 1 evaluation & team check-in; verify all remaining RTL modules (`Mod 2–5`) & VCD plots | **DONE early** (All 5 unit TBs + 2,947 x 2 Verilator + `xsim` passed) |
| **4:00 – 7:00 PM** | Package Custom IP, integrate Zynq7 BD + AXI-DMA + GPIO + official ZedBoard XDC, timing closure | **DONE early** (Bitstream `ps4_system_wrapper.bit` & `.xsa` built cleanly) |
| **7:00 – 10:00 PM** | **Review 2 Readiness (60% Audit):** Bare-metal C ELF + OOC MAC area/power comparisons | **DONE early** (`ps4_demo_app.elf` built + OOC `2.66x` LUT / `3.00x` dyn power advantage) |
| **10:00 PM – 6:00 AM** | ZedBoard hardware programming, `SW0`/`BTNC`/`BTNU`/`LD[7:0]` live demo debug, `uart_capture.py` ARM vs. PL runs | **NEXT (on lab ZedBoard)** |
| **6:00 – 9:00 AM** | Final `BENCHMARKS.md` + `PS4_BitSerial_ZedRush_Final.pptx` live ARM update, dry-run Review 3 pitch | **READY** (`BENCHMARKS.md` & 7-slide PPT auto-rebuild cleanly after UART capture) |
