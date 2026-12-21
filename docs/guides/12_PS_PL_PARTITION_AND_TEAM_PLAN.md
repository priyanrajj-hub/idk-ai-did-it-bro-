# 12 · PS–PL Partition & Team Workstream Split

---

## 1. Strict PS vs. PL Partition (Rule 2 Compliance)

| Domain | Exact Responsibilities | Files |
|---|---|---|
| **PS · Processing System** (`ARM Cortex-A9`, `666.67 MHz`, `512 MB DDR3`) | Holds `2,947` quantized UCI HAR test vectors (`sw/model_data.h`); reads `SW[7:0]` & `BTN[4:0]`; packs `561 B + 3 pad B` DMA buffer; flushes D-cache; triggers `axi_dma_0` MM2S; reads AXI4-Lite registers; runs `-O2` plain-C baseline for timing; prints `@JSON` on `J14` UART (`115200 8N1`) | [`sw/main.c`](../../sw/main.c), [`sw/model_data.h`](../../sw/model_data.h), [`sw/build_sw.py`](../../sw/build_sw.py) |
| **PL · Programmable Logic** (`XC7Z020` fabric, `100 MHz`, **`0` DSP48**) | Runs **all 5 core modules**: AXI4-Stream unpacking & BRAM controller (**M1**), `16`-PE shift-add/sub array (**M2**), `SW0` precision FSM & cycle counter (**M3**), bias/ReLU/shift/saturate/ArgMax (**M4**), AXI4-Lite registers & `LD[7:0]` LEDs (**M5**) | [`rtl/ps4_bitserial_top.v`](../../rtl/ps4_bitserial_top.v), [`rtl/bit_serial_serializer_bram.v`](../../rtl/bit_serial_serializer_bram.v), [`rtl/bit_serial_pe_array.v`](../../rtl/bit_serial_pe_array.v), [`rtl/precision_ctrl_fsm.v`](../../rtl/precision_ctrl_fsm.v), [`rtl/post_proc_argmax.v`](../../rtl/post_proc_argmax.v), [`rtl/axi_demo_if.v`](../../rtl/axi_demo_if.v) |
| **Host Laptop** | Chrome/Edge WebSerial live dashboard (`https://ps4-judge-rag.vercel.app`), Python HIL checker, local Verilator studio | [`judge_rag/`](../../judge_rag/), [`app/`](../../app/), [`tools/hil_test.py`](../../tools/hil_test.py), [`sw/uart_capture.py`](../../sw/uart_capture.py) |

---

## 2. Team Split (Zed Rush, Amrita Chennai)

| Team Member | Register No. | Primary Workstreams & Ownership |
|---|---|---|
| **PRIYANRAJ J** | `CCE25020` | Golden model & QAT quantization (`golden/`), RTL modules M1–M3 (`rtl/`), bare-metal ARM firmware (`sw/`), HIL/WebSerial integration & deployed dashboard (`judge_rag/`) |
| **MAHADEVAN MS** | `CCE25004` | RTL modules M4–M5 (`rtl/`), self-checking testbenches & Verilator/xsim verification (`tb/`), Vivado batch Tcl flow & pin constraints (`vivado/`), plain-language docs & presentation (`docs/`) |

Detailed PS–PL module proofs: [`proofs/02_rule_ps_pl_5_modules.md`](../../proofs/02_rule_ps_pl_5_modules.md) and [`rtl/README.md`](../../rtl/README.md).
