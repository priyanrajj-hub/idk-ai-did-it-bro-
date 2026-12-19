# PS–PL Partition — PS 4: Hardware vs. Software Responsibilities

> **What is this file?** A plain-English two-column breakdown of what runs on the ARM Cortex-A9 Processing System (PS) versus the FPGA Programmable Logic (PL), and why each part belongs there.

---

## 1. Strict PS–PL Boundary

Under Mandatory Rule 1 (`Zed_Rush_Problem_Statements.pdf`), all neural computation must run inside the **PL** (`Programmable Logic`), while the **ARM** (`Advanced RISC Machine`) Cortex-A9 **PS** (`Processing System`) acts only as loader, controller, demo host, and unaccelerated **C** (`C Programming Language`) baseline runner.

| ARM Cortex-A9 Processing System (PS) | Zynq-7000 Programmable Logic (PL @ `100 MHz`, `0 DSP48E1`) |
|---|---|
| **1. Vector & Memory Management:** Holds `300` quantized **UCI HAR** (`University of California Irvine Human Activity Recognition`) test vectors in **DDR3** (`Double Data Rate 3` memory via `sw/model_data.h`) or accepts custom vectors over **USB-UART** (`Universal Serial Bus to Universal Asynchronous Receiver-Transmitter`). Flushes CPU data cache (`Xil_DCacheFlushRange`) before **DMA** (`Direct Memory Access`). | **1. Module 1 (`rtl/bit_serial_serializer_bram.v`):** Receives `32-bit` **AXI4-Stream** (`Advanced eXtensible Interface 4 Stream`) frames (`141` beats = `561` features) with full `TVALID`/`TREADY`/`TLAST` handshaking, stores input/hidden vectors + dual-precision weights in **BRAM** (`Block Random-Access Memory`), and emits bits **LSB**-first (`Least Significant Bit`). |
| **2. DMA & Register Control:** Programs **AXI-DMA** (`axi_dma_0` @ `0x4040_0000` over `HP0` [`High Performance Port 0`]) to stream `564`-byte frames to PL, and reads/writes **AXI4-Lite** registers (`0x4000_0000` over `GP0` [`General Purpose Port 0`]) and **GPIO** (`General-Purpose Input/Output`, `0x4120_0000`). | **2. Module 2 (`rtl/bit_serial_pe_array.v`):** Runs `16` parallel **MAC**-free (`Multiply-Accumulate`) **PEs** (`Processing Elements`) using **LUT** (`Look-Up Table`) carry-chain adders (`(* use_dsp = "no" *)`), `26-bit` signed accumulators, and **MSB** (`Most Significant Bit`) sign-plane subtraction. |
| **3. Unaccelerated Software Baseline:** Runs plain integer C loops (`arm_baseline_infer`) on the Cortex-A9 CPU using the exact same weights and inputs, timed with the Cortex-A9 Global Timer (`XTime_GetTime`). | **3. Module 3 (`rtl/precision_ctrl_fsm.v`):** Reads synchronized slide switch **`SW0`** (`Slide Switch 0`, pin `F22`) via a 2-flip-flop (`2-FF`) **CDC** (`Clock Domain Crossing`) synchronizer (or AXI4-Lite override) and sequences FC1 (`4` tiles) -> Post1 -> FC2 (`1` tile) -> Post2. |
| **4. Live Demo & Telemetry Output:** Polls ZedBoard buttons `BTN[4:0]` and upper switches `SW[7:1]`, formats human tables and `@JSON` responses over `115200 8N1` UART (`J14`), and talks to **PS 4 Edge AI Studio** / `tools/hil_test.py`. | **4. Module 4 (`rtl/post_proc_argmax.v`):** Adds `26-bit` signed bias, applies **ReLU** (`Rectified Linear Unit`, FC1 only), arithmetic right-shift (`>>>`), saturation, hidden BRAM writeback, and 6-class **ArgMax** (`Argument of the Maximum`). |
| — *(No neural inference math executes on PS for the accelerated path.)* | **5. Module 5 (`rtl/axi_demo_if.v`):** Exposes 9 AXI4-Lite status/cycle/accuracy registers, hardwired `0-DSP48` flag (`STATUS[4] = 1`), and drives ZedBoard **LEDs** (`Light-Emitting Diodes`) `LD[7:0]`. |

---

## 2. Why This Partition Makes Engineering Sense

- **Why keep DDR3 loading, UART, and baseline on ARM PS?**
  Holding `300+` test vectors in `512 MB` DDR3, formatting `115200 bps` JSON strings, and timing a sequential C baseline do not benefit from custom **FPGA** (`Field-Programmable Gate Array`) gates and are clean in bare-metal C.
- **Why put all 5 compute/control modules in FPGA PL?**
  1. `P = 16` parallel bit-serial PEs run simultaneously on every clock edge without using a single **DSP48E1** (`Digital Signal Processing 48-bit`) slice.
  2. Reading one `128-bit` or `64-bit` weight word from BRAM once and holding it constant across `4` or `8` bit-plane cycles cuts weight memory accesses by `4x–8x`.
  3. Hardware cycle counters inside `precision_ctrl_fsm` guarantee exact, deterministic latency (`18,544` cycles in 8-bit vs. `9,312` cycles in 4-bit = `1.991x` speedup) unaffected by CPU cache misses.
