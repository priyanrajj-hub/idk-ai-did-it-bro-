# PS 4 Benchmarks — Observed Results

## 1. Resource Utilization & 100 MHz Timing Closure (xc7z020clg484-1)
| Metric | Vivado 2026.1 Post-Impl (Full SoC w/ PS7+DMA+GPIO+IP) | Yosys `synth_xilinx` (Standalone `ps4_bitserial_top`) |
|---|---|---|
| **Slice LUTs** | 2879 / 53200 (5.41%) | 2014 / 53,200 |
| **Slice Registers (FFs)** | 2701 / 106400 (2.54%) | 805 / 106,400 |
| **Block RAM (36Kb eq.)** | 24.5 / 140 (17.50%) | 9 RAMB36 + 11 RAMB18 |
| **DSP48E1 Slices** | **0 / 220 (0.00%)** | **0** |
| **Inferred Latches** | **0** | **0** |
| **WNS @ 100 MHz** | 1.413 ns | n/a (timing via Vivado) |
| **Fmax** | 116.46 MHz | n/a |
| **On-Chip Power** | 1.757 W (dyn 1.61 W) | n/a |

## 2. Accuracy, Bit-Exactness & 4-bit vs. 8-bit Latency
| Mode | UCI HAR Test Accuracy (N=2,947) | RTL vs. Python Mismatches | PL Cycles / Vector | PL Latency @ 100 MHz |
|---|---|---|---|---|
| **Float32 Baseline** | 94.67% | n/a | n/a | n/a |
| **8-bit High-Accuracy (`SW0=1`, W8A8)** | 94.88% (target >= 92%) | **0 / 2,947** (Verilator + Icarus) | 19,106 | 191.06 us |
| **4-bit Fast Mode (`SW0=0`, W4A4)** | 95.22% | **0 / 2,947** (Verilator + Icarus) | 9,874 | 98.74 us |
| **8-bit -> 4-bit Speedup** | — | Bit-exact both modes | **1.935x (~2.0x)** | **1.935x** |

## 3. MAC-Free Bit-Serial (P=16) vs. Conventional Parallel MAC Baseline
| Design (P = 16 Parallel PEs) | Yosys LUTs | Yosys DSP48E1 | Vivado OOC LUTs | Vivado OOC FFs | Vivado OOC DSP48E1 | Vivado OOC Dynamic Power / Fmax |
|---|---|---|---|---|---|---|
| **Bit-Serial PE Array (Ours)** | 866 | **0** | 578 | 416 | **0** | 0.007 W / 299.76 MHz |
| **Conventional MAC (`FORCE_LUT=1`)** | 2653 | 0 | 1537 | 416 | 0 | 0.021 W / 366.84 MHz |
| **Conventional MAC (`FORCE_LUT=0`, DSP)** | 2 | 16 | 37 | 0 | 16 | 0.018 W / n/a (0 slice FFs) |

## 4. PL Accelerator vs. ARM Cortex-A9 C Baseline
| Mode | PL Compute Latency | ARM Cortex-A9 C Baseline Latency | Measured Speedup (ARM / PL) |
|---|---|---|---|
| **8-bit (`W8A8`)** | 191.06 us (19,106 cyc @ 100 MHz) | pending (awaiting physical ZedBoard UART capture) | pending (awaiting physical ZedBoard UART capture) |
| **4-bit (`W4A4`)** | 98.74 us (9,874 cyc @ 100 MHz) | pending (awaiting physical ZedBoard UART capture) | pending (awaiting physical ZedBoard UART capture) |
