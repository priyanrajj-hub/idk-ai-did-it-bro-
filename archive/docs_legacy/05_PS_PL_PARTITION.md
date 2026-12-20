# PS vs. PL Partitioning (Who Does What)

**What is this file?** This explains which jobs run on the ARM CPU software side (**PS**) and which jobs run inside the custom FPGA hardware (**PL**).

Abbreviations used here: **PS** (Processing System, ARM CPU), **PL** (Programmable Logic, FPGA hardware), **ARM** (Advanced RISC Machine Cortex-A9 processor), **DMA** (Direct Memory Access), **MM2S** (Memory-Mapped to Stream), **UART** (Universal Asynchronous Receiver-Transmitter serial link), **GPIO** (General-Purpose Input/Output), **BRAM** (Block Random Access Memory), **PE** (Processing Element), **FSM** (Finite State Machine), **ReLU** (Rectified Linear Unit), **ArgMax** (pick largest class score), **DSP48E1** (hardware multiplier slice), **SW0** (slide switch 0), **LD[7:0]** (8 green ZedBoard LEDs).

## Simple Rule
- **ARM CPU (PS)** does **zero neural math for the accelerator**. It acts like a manager and a fair ruler to time a plain C baseline.
- **FPGA Hardware (PL)** runs **all 5 neural inference modules** at `100 MHz` with **`0` DSP48E1** slices.

## Side-by-Side Split

| Job | ARM Cortex-A9 PS (`sw/main.c`) | Zynq-7000 PL (`rtl/*.v` @ 100 MHz) |
|---|---|---|
| **Data storage** | Holds `300` quantized test vectors in DDR3 RAM (`sw/model_data.h`). | Holds weights and active input/hidden vectors in on-chip BRAM (`22 RAMB36 + 3 RAMB18`). |
| **Sending inputs** | Starts **AXI-DMA** MM2S (`0x4040_0000`) to stream 564 bytes (`141` 32-bit beats) after flushing CPU cache. | Unpacks the AXI4-Stream bytes into BRAM with full backpressure stall handling (`bit_serial_serializer_bram`). |
| **Math engine** | Runs a separate plain C baseline (`arm_baseline_infer`, `-O2`) **only** to measure speedup and check parity. | Runs **16 parallel bit-serial PEs** with zero `*` operators and 26-bit accumulators (`bit_serial_pe_array`). |
| **Mode switching** | Can request software override via `CTRL[2:1]` or hand control back to physical `SW0`. | Synchronizes physical `SW0` with 2 flip-flops and sequences FC1 -> Post1 -> FC2 -> Post2 (`precision_ctrl_fsm`). |
| **Post-processing** | Never touches hidden activations or logits for the PL result. | Adds bias, applies ReLU, right-shifts, clamps, saves hidden layer, picks final class (`post_proc_argmax`). |
| **Demo & telemetry** | Polls registers (`0x4000_0000`) and GPIO (`0x4120_0000`), prints live `@JSON` over USB-UART (`115200 8N1`). | Exposes 9 AXI4-Lite registers, latches 4-bit and 8-bit cycle counts, lights `LD[7:0]` (`axi_demo_if`). |

## Memory Addresses (`xparameters.h` / `sw/main.c`)
- `0x4000_0000`: Our accelerator AXI4-Lite registers (`ps4_core_0`, Module 5 `axi_demo_if`).
- `0x4040_0000`: AXI-DMA MM2S control registers (`axi_dma_0`).
- `0x4120_0000`: ZedBoard push buttons (`BTN[4:0]`) and slide switches (`SW[7:1]`) (`axi_gpio_0`).
- `J14` USB-UART: `ps7_uart_1` serial console at `115200` baud, `8N1`.

## Why this split is great for judges
1. It is honest: **100%** of the accelerated AI compute runs in custom FPGA logic.
2. It is fast to compare: the ARM runs the exact same quantized integer network on the exact same sample so `parity` proves bit-exact match.
3. For detailed hardware timing and risks, see [partition_and_plan.md](partition_and_plan.md).
