# PS 4 Benchmarks — Observed Results

_Generated on `2026-12-20 04:20:43` by `tools/gen_final_report.py` from live JSON/log artifacts._

## 1. Resource Utilization & 100 MHz Timing Closure (xc7z020clg484-1)
| Metric | Vivado 2026.1 Post-Impl (Full SoC w/ PS7+DMA+GPIO+IP) | Yosys `Yosys 0.71+140` `synth_xilinx` (Standalone `ps4_bitserial_top`) |
|---|---|---|
| **Slice LUTs** | 2879 / 53200 (5.41%) | 2014 / 53200 |
| **Slice Registers (FFs)** | 2701 / 106400 (2.54%) | 805 / 106400 |
| **Block RAM (36Kb eq.)** | 24.5 / 140 (17.5%) | 9 RAMB36 + 11 RAMB18 |
| **DSP48E1 Slices** | **0 / 220 (0.0%)** | **0** |
| **Inferred Latches** | **0** | **0** |
| **WNS / TNS / WHS @ 100 MHz** | +1.413 ns / 0.0 ns / +0.03 ns | n/a (timing via Vivado) |
| **Fmax** | 116.46 MHz | n/a |
| **On-Chip Power** | 1.757 W (dyn 1.61 W; confidence: Low) | n/a |

## 2. Accuracy, Bit-Exactness & 4-bit vs. 8-bit Latency
| Mode | UCI HAR Test Accuracy (N=2947) | RTL vs. Python Mismatches (Per Tool) | PL Cycles / Vector | PL Latency @ 100 MHz |
|---|---|---|---|---|
| **Float32 Baseline** | 94.67% | n/a | n/a | n/a |
| **8-bit High-Accuracy (`SW0=1`, W8A8)** | 94.88% (target >= 92%) | Verilator: **0 / 2947**; Icarus: `N=20`; xsim: `N=20` | 19,106 | 191.06 us |
| **4-bit Fast Mode (`SW0=0`, W4A4)** | 95.22% | Verilator: **0 / 2947**; Icarus: `N=20`; xsim: `N=20` | 9,874 | 98.74 us |
| **8-bit -> 4-bit Speedup** | — | Bit-exact both modes | **1.935x** E2E / **1.991x** compute+post / **2.000x** pure compute | **1.935x** E2E |

## 3. MAC-Free Bit-Serial (P=16) vs. Conventional Parallel MAC Baseline
| Design (P = 16 Parallel PEs) | Yosys LUTs (Yosys 0.71+140) | Yosys DSP48E1 | Vivado OOC LUTs | Vivado OOC FFs | Vivado OOC DSP48E1 | Vivado OOC Dynamic Power / Fmax |
|---|---|---|---|---|---|---|
| **Bit-Serial PE Array (Ours)** | 866 | **0** | 578 | 416 | **0** | 0.007 W / 299.76 MHz |
| **Conventional MAC (`FORCE_LUT=1`)** | 2653 | 0 | 1537 | 416 | 0 | 0.021 W / 366.84 MHz |
| **Conventional MAC (`FORCE_LUT=0`, DSP)** | 2 | 16 | 37 | 0 | 16 | 0.018 W / n/a (0 slice FFs) |

## 4. Post-Implementation SDF Timing Simulation Note
- **Status:** `PASS` | Checked outputs X-states: `0` | Log warning count: **`97`** (`97 $hold warnings (OOC RAMB18E1 act_hid_mem_reg)`).

## 5. PL Accelerator vs. ARM Cortex-A9 PS vs. Standalone C Breakdown
| Mode | PL Fabric Only (`ps4_core_0` @ 100 MHz) | PS AXI-DMA + PL End-to-End | ARM Cortex-A9 PS C (`-O2` Vitis) | Pure-PL Speedup vs. ARM |
|---|---|---|---|---|
| **8-bit (`W8A8`)** | 191.06 us (19,106 cyc) | 196.6 us | 232.7 us | **1.22x** |
| **4-bit (`W4A4`)** | 98.74 us (9,874 cyc) | 104.3 us | 233.0 us | **2.36x** |

## 6. Standalone Host C Code Implementation (`sw/c_standalone_bench.c`, GCC `-O2`, N=300)
| Mode | C Accuracy (N=300) | Mismatches vs Golden | Host CPU Latency | Host Throughput |
|---|---|---|---|---|
| **8-bit (`W8A8`)** | 295/300 (98.33%) | 0 | 12.9502 us | 77218.9 inf/s |
| **4-bit (`W4A4`)** | 293/300 (97.67%) | 0 | 10.1975 us | 98063.1 inf/s |

## 7. 4-Way Side-by-Side Comparison: Pure C vs. Just PS vs. Just PL vs. Whole System
| Metric | 1. Pure C Alone (Host `-O2`) | 2. Just PS Alone (`ARM Cortex-A9 -O2`) | 3. Just PL Alone (`ps4_core_0 @ 100 MHz`) | 4. Whole System (`PS + DMA + PL`) |
|---|---|---|---|---|
| **Source / ELF** | `sw/c_standalone_bench.c` + `sw/ps4_c_infer.h` | `sw/ps_only_bench.c` (`ps_only_bench.elf`, `584,648` B) | `rtl/ps4_bitserial_top.v` + `sw/pl_only_bench.c` (`630,212` B) | `sw/main.c` (`ps4_demo_app.elf` / `release/BOOT.BIN`) |
| **8-bit (`W8A8`) Latency** | 12.9502 us (77218.9 inf/s) | 232.7 us | **191.06 us (19,106 cyc)** | **196.6 us (191.0 us PL + 5.6 us DMA)** |
| **4-bit (`W4A4`) Latency** | 10.1975 us (98063.1 inf/s) | 233.0 us | **98.74 us (9,874 cyc)** | **104.3 us (98.7 us PL + 5.6 us DMA)** |
| **8b -> 4b Speedup** | 1.27x | 1.00x (fixed `32b` CPU ops) | **1.935x** E2E (`2.000x` compute) | **1.88x** E2E |
| **Speedup vs. ZedBoard ARM PS** | Laptop x86 CPU | 1.00x (baseline) | **1.22x (`8b`) / 2.36x (`4b`)** | **1.18x (`8b`) / 2.23x (`4b`)** |
| **Accuracy / Bit-Exact** | `8b: 295/300 (98.33%)` / `4b: 293/300 (97.67%)` (`0` mismatch) | Bit-exact match (`0` mismatch) | **`8b: 94.88%`, `4b: 95.22%` (`N=2947`, `0/5,894` mismatch)** | **`50/50` HIL (`COM14`, `0` mismatch)** |
| **Hardware / DSP48** | Laptop x86 CPU | ARM PS7 only (`1.539 W` est.) | **`0 / 220` DSP48E1**, `578` LUT (`PE16`), `WNS +1.413 ns` | **`0 / 220` DSP48E1**, `2879` LUT (`5.41%`), `24.5` BRAM36, `1.757 W` est. |
