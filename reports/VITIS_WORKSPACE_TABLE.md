# Vitis 2026.1 Workspace Benchmarks & Connection Components (`C:\ps4_vitis_all_ws`)

## 1. All Compiled Vitis Platform / App Components (`-O2` ARM Cortex-A9)
| Vitis Component | Role / Connection Under Test | `.text` (B) | `.data` (B) | `.bss` (B) | Total RAM/ROM `dec` | Disk `.elf` (B) |
|---|---|---|---|---|---|---|
| `fsbl` | First Stage Boot Loader (Zynq PS7 init + bitstream loader) | 90,941 | 9,012 | 76,332 | 176,285 | 581,812 |
| `ps_only_bench` | Just PS Alone: ARM Cortex-A9 -O2 C MLP benchmark (Zero PL/DMA) | 440,385 | 1,436 | 23,028 | 464,849 | 584,556 |
| `pl_only_bench` | Just PL Alone: FPGA bit-serial accelerator benchmark (Zero ARM math) | 371,433 | 1,436 | 23,616 | 396,485 | 629,080 |
| `conn_periph_bench` | All Peripherals & Connections: AXI4-Lite, AXI-DMA HP0, AXI-GPIO, DDR3, UART1, Global Timer | 371,793 | 1,436 | 23,616 | 396,845 | 630,432 |
| `all_benchmarks_suite` | All-in-One Vitis Suite: PS vs PL vs Whole System + Connection Table on UART | 446,593 | 1,436 | 23,616 | 471,645 | 635,592 |
| `ps4_demo_app` | Full Production ZedBoard App: Live SW[7:0] / BTN[4:0] / LD[7:0] / WebSerial @JSON | 458,985 | 1,444 | 28,352 | 488,781 | 686,220 |

## 2. 4-Way Measured Comparison: Pure C vs. Just PS vs. Just PL vs. Whole System (`COM14`, `N=300`)
| Metric | 1. Pure C Alone (Host `-O2`) | 2. Just PS Alone (`ps_only_bench`) | 3. Just PL Alone (`pl_only_bench`) | 4. Whole System (`all_benchmarks_suite` / `ps4_demo_app`) |
|---|---|---|---|---|
| **8-bit (`W8A8`) Latency** | 12.9502 us | **232.6 us** | **191.0 us** (`19,106` cyc) | **196.7 us** (`DMA+PL E2E`) |
| **4-bit (`W4A4`) Latency** | 10.1975 us | **232.8 us** | **98.7 us** (`9,874` cyc) | **104.3 us** (`DMA+PL E2E`) |
| **Speedup vs. ARM PS** | Laptop x86 CPU | 1.00x (baseline) | **1.21x (`8b`) / 2.35x (`4b`)** | **1.18x (`8b`) / 2.23x (`4b`) E2E** |

## 3. Connected SoC Peripherals (`ps4_system.xsa` Hardware Links)
| Connected Block / Plugin Interface | Base Address | Purpose in Vitis / ZedBoard SoC |
|---|---|---|
| `ps4_core_0` (`AXI4-Lite GP0`) | `0x4000_0000` | Control/Mode Override (`0x00`), Status/Magic/0-DSP48 (`0x04`), Prediction (`0x08`), Cycles (`0x0C..0x1C`), Config (`0x20`) |
| `axi_dma_0` (`MM2S -> HP0`) | `0x4040_0000` | High-speed 564-byte (`141 x 32b` beats) DDR3 -> AXI4-Stream feature frame burst (`5.6 us` total overhead) |
| `axi_gpio_0` (`BTN` & `SW`) | `0x4120_0000` | Ch1: `BTN[4:0]` (`C/D/L/R/U`), Ch2: `SW[7:1]` sample selector + PL `SW0` precision |
| `ps7_uart_1` (`J14 115200 8N1`) | `0xE000_1000` | Real-time JSON telemetry (`@JSON`), interactive CLI commands, and WebSerial dashboard stream |
| `ps7_globaltimer_0` | `0xF8F0_0200` | `333.33 MHz` (`3.00 ns`/tick) hardware timer calibrated via `PS4_GTIMER_HZ` |
| `ps7_ddr_0` (`512 MB DDR3`) | `0x0010_0000` | Stores embedded UCI HAR test weights/vectors (`model_data.h`) and 64-byte cache-aligned DMA TX buffer |
