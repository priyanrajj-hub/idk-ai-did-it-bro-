# Standalone PS, PL & C Implementation Benchmarks (Vitis 2026.1 Guide)

Complete guide for building, isolating, and benchmarking each layer independently on **Digilent ZedBoard (`xc7z020clg484-1`)** using **AMD Vitis Unified IDE 2026.1**, **Vivado 2026.1**, and standard **C99 (`gcc -O2`)**.

---

## 1. Quick Fix for Open Vitis Unified IDE 2026.1 Window

If you have Vitis 2026.1 open at **"Create Platform Component -> Select hardware design (XSA)"**:

1. Click **`Browse`** next to `Hardware Design (XSA) For Implementation`.
2. Select:
   ```text
   C:\Users\PRIYANRAJ J\.gemini\antigravity\scratch\ps4-bitserial\release\ps4_system_wrapper.xsa
   ```
3. Click **`Next`** -> choose OS **`standalone`**, Processor **`ps7_cortexa9_0`** -> **`Finish`**.

**Even faster shortcut:** A pre-built Vitis 2026.1 workspace containing the platform **`ps4_zed_plat`** and all **three standalone `-O2` applications** is already generated at:
```text
C:\ps4_vitis_bench_ws
```
In Vitis 2026.1 simply click **`File -> Set Workspace ...`** (`Ctrl+K, Ctrl+O`), pick **`C:\ps4_vitis_bench_ws`**, and inspect/run `ps_only_bench`, `pl_only_bench`, and `ps4_demo_app` directly.

![Vitis Unified IDE 2026.1 Benchmarks Workspace](screenshots/21_vitis_2026_1_benchmarks_workspace.png)

---

## 2. Measured PS vs. PL vs. C Implementation Benchmark Summary

| Target Layer Under Test | Source File / Binary | Compiler / Tool (`Flags`) | 8-bit (`W8A8`) | 4-bit (`W4A4`) | Accuracy / Parity |
|---|---|---|---|---|---|
| **1. Pure C Code Alone (Host CPU)** | `sw/c_standalone_bench.c` + `sw/ps4_c_infer.h` | GCC `11.4.0` (`-O2 -std=c99`) | **`12.9502 us/vec`** (`77,218.9 inf/s`) | **`10.1975 us/vec`** (`98,063.1 inf/s`) | `98.33%` (`8b`) / `97.67%` (`4b`), **`0/300` mismatches** |
| **2. PS Standalone (ARM Cortex-A9 Alone)** | `sw/ps_only_bench.c` -> `ps_only_bench.elf` (`584,648 B`) | Vitis `2026.1` (`-O2`, Global Timer `333.33 MHz`, no PL/DMA) | **`232.7 us/vec`** *(measured via `COM14` C baseline)* | **`233.0 us/vec`** *(measured via `COM14` C baseline)* | Exact integer match to PL (`0` mismatches) |
| **3. PL Standalone (FPGA Fabric Alone)** | `rtl/ps4_bitserial_top.v` / `sw/pl_only_bench.c` (`630,212 B`) | Vivado `2026.1` (`100 MHz`) + Verilator `2,947x2` | **`191.06 us`** (`19,106 cyc`, `94.88%`) | **`98.74 us`** (`9,874 cyc`, `95.22%`) | **`0/5,894` RTL mismatches**, **`0/220` DSP48E1**, `WNS +1.413 ns` |
| **4. Full SoC End-to-End (`DMA + PL`)** | `sw/main.c` -> `ps4_demo_app.elf` (`686,316 B`) & `BOOT.BIN` | Vitis `2026.1` (`-O2`, AXI-DMA `MM2S` `564 B` + PL) | **`196.6 us/vec`** (`5.6 us` DMA overhead) | **`104.3 us/vec`** (`5.6 us` DMA overhead) | **`50/50` hardware HIL bit-exact (`COM14`)** |
| **Pure PL Speedup vs. ARM `-O2` C** | `reports/hil.json` (`COM14`) | Measured Cortex-A9 Global Timer vs. PL `CYCLE_CNT` | **`1.22x`** vs. ARM (`1.935x` `8b->4b`) | **`2.36x`** vs. ARM | End-to-end DMA+PL faster in **both** modes (`1.18x` / `2.23x`) |

---

## 3. How to Test Each Component Completely Alone

### A. Test the C Code Implementation Alone (No ZedBoard, No Vivado, No Vitis)
Runs only `sw/c_standalone_bench.c` + `sw/ps4_c_infer.h` + `sw/model_data.h` over `300 x 50 = 15,000` inferences per mode:

```bash
gcc -O2 -Wall -Wextra -std=c99 sw/c_standalone_bench.c -o sw/build/c_standalone_bench
./sw/build/c_standalone_bench 50
```
- **What passes:** `acc_pct` matches golden (`295/300` in 8b, `293/300` in 4b), `mismatches: 0`, and host timing prints cleanly. Saved proof: `reports/bench_c_standalone.json`.

### B. Test the PS (ARM Cortex-A9) Alone in Vitis (No PL Accelerator / No DMA)
Uses `sw/ps_only_bench.c` (`sw/build/ps_only_bench.elf`), which runs ONLY `ps4_c_infer()` on `ps7_cortexa9_0` (`666.67 MHz`, `-O2`) timed with `XTime_GetTime()` (`333.33 MHz` Global Timer) with **zero calls** to `0x4000_0000` or `0x4040_0000`:

1. Rebuild all Vitis standalone ELFs cleanly anytime:
   ```powershell
   python -u sw/build_vitis_benchmarks.py
   ```
2. Or in Vitis Unified IDE (`C:\ps4_vitis_bench_ws`): right-click **`ps_only_bench`** -> **Run** (over JTAG `J17 PROG`, while monitoring `J14` UART at `115200 8N1`).
3. **What passes:** UART prints `@JSON {"bench":"ps_only","mode":"W8A8",...,"golden_exact":300,"pl_used":false}` and same for `W4A4`.

### C. Test the PL (FPGA Core) Alone (No ARM Neural Math)
Two independent checks isolate the PL hardware completely:

1. **Pure Verilog PL Benchmark (Simulation + Synthesis Gates, No PS C Code):**
   ```powershell
   python -u tb/run_sims.py --tool verilator --samples 20
   python -u tb/run_sims.py --tool iverilog --samples 20
   python -u tb/run_sims.py --tool xsim --samples 20
   ```
   - Verilator verifies all **`2,947 x 2 = 5,894`** vectors with `0` mismatches, exact `19,106` (`8b`) and `9,874` (`4b`) PL cycles, and `reports/summary.json` confirms `0/220 DSP48E1`, `0` latches, `WNS = +1.413 ns` (`Fmax = 116.46 MHz`).

2. **On-Board PL-Only Benchmark via Vitis (`sw/pl_only_bench.c` -> `pl_only_bench.elf`):**
   - Contains **zero** software MLP math — only streams `564`-byte DMA packets to `ps4_core_0` and reads `PS4_REG_STATUS`, `PS4_REG_PREDICTION`, and `PS4_REG_CYCLE_CNT`.
   - In Vitis IDE (`C:\ps4_vitis_bench_ws`): right-click **`pl_only_bench`** -> **Run** (ensure `ps4_system_wrapper.bit` is programmed on FPGA!).
   - **What passes:** `Magic=0x5053 (OK)`, `0-DSP48 Flag=1`, `BitExact=300/300` in both `W8A8` (`19,106 cyc` = `191.0 us`) and `W4A4` (`9,874 cyc` = `98.7 us`), `8b/4b Ratio = 1.93x`.

### D. Prove Combined PS + PL Accelerator on Live ZedBoard (`BOOT.BIN` + `COM14`)
If you already booted from SD card `release/BOOT.BIN` (no `J17` JTAG cable needed), verify the live board over `J14` UART (`COM14`):
```powershell
python tools/hil_test.py --port COM14 --samples 50 --sw0-check
```
*(Close any serial monitor or Chrome WebSerial tab using `COM14` before running `hil_test.py`.)*
