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

**Even faster shortcut:** A complete Vitis 2026.1 workspace containing platform **`ps4_zed_plat`** and all **five `-O2` benchmark/connection apps** (`ps_only_bench`, `pl_only_bench`, `conn_periph_bench`, `all_benchmarks_suite`, `ps4_demo_app`) + `VITIS_ALL_BENCHMARKS_TABLE.md` is already built at:
```text
C:\ps4_vitis_all_ws
```
In Vitis 2026.1 click **`File -> Set Workspace ...`** (`Ctrl+K, Ctrl+O`) and pick **`C:\ps4_vitis_all_ws`**.

![Vitis Unified IDE 2026.1 Benchmarks Workspace](screenshots/21_vitis_2026_1_benchmarks_workspace.png)

---

## 2. 4-Way PS vs. PL vs. Standalone C vs. Whole System Comparison

| Metric | **1. Pure C Alone** *(Host GCC `-O2`)* | **2. Just PS Alone** *(ARM Cortex-A9 `-O2`, Zero PL)* | **3. Just PL Alone** *(`ps4_core_0 @ 100 MHz`, Zero ARM Math)* | **4. Whole System** *(`PS + DMA + PL`, `BOOT.BIN`)* |
|---|---|---|---|---|
| **Source / ELF** | `sw/c_standalone_bench.c` + `sw/ps4_c_infer.h` | `sw/ps_only_bench.c` (`ps_only_bench.elf`, `584,648` B) | `rtl/ps4_bitserial_top.v` + `sw/pl_only_bench.c` (`630,212` B) | `sw/main.c` (`ps4_demo_app.elf` / `release/BOOT.BIN`) |
| **8-bit (`W8A8`) Latency** | `12.099 us` live (`12.9502 us` JSON) | **`232.7 us`** *(Global Timer `COM14`)* | **`191.06 us`** (`19,106` cyc) | **`196.6 us`** (`191.0 us` PL + `5.6 us` DMA) |
| **4-bit (`W4A4`) Latency** | `9.920 us` live (`10.1975 us` JSON) | **`233.0 us`** *(Global Timer `COM14`)* | **`98.74 us`** (`9,874` cyc) | **`104.3 us`** (`98.7 us` PL + `5.6 us` DMA) |
| **8b -> 4b Speedup** | `1.27x` *(host cache)* | **`1.00x`** *(fixed `32b` ARM ops)* | **`1.935x` E2E** (`2.000x` pure compute) | **`1.885x` E2E** (`196.6` -> `104.3 us`) |
| **Speedup vs. ZedBoard ARM PS** | Laptop x86 CPU | `1.00x` (baseline) | **`1.22x` (`8b`) / `2.36x` (`4b`)** | **`1.18x` (`8b`) / `2.23x` (`4b`)** |
| **Accuracy / Parity** | `8b: 98.33%`, `4b: 97.67%` (`N=300`, `0` mismatch) | Bit-exact match (`0` mismatch) | **`8b: 94.88%`, `4b: 95.22%` (`N=2,947`, `0/5,894` mismatch)** | **`50/50` hardware HIL (`COM14`, `0` mismatch)** |
| **DSP48E1 & Resources / Power** | Laptop CPU | PS7 only (`1.539 W` est.) | **`0 / 220` DSP48**, `578` LUT (`PE16`), `WNS +1.413 ns` | **`0 / 220` DSP48**, `2,879` LUT (`5.41%`), `1.757 W` est. (`0.071 W` PL) |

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
2. Or in Vitis Unified IDE (`C:\ps4_vitis_all_ws`): right-click **`ps_only_bench`** -> **Run** (over JTAG `J17 PROG`, while monitoring `J14` UART at `115200 8N1`).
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
   - In Vitis IDE (`C:\ps4_vitis_all_ws`): right-click **`pl_only_bench`** -> **Run** (ensure `ps4_system_wrapper.bit` is programmed on FPGA!).
   - **What passes:** `Magic=0x5053 (OK)`, `0-DSP48 Flag=1`, `BitExact=300/300` in both `W8A8` (`19,106 cyc` = `191.0 us`) and `W4A4` (`9,874 cyc` = `98.7 us`), `8b/4b Ratio = 1.93x`.

### D. Test All Peripherals, Connections & Full Comparison Inside Vitis (`conn_periph_bench` & `all_benchmarks_suite`)
- **`sw/conn_periph_bench.c` (`conn_periph_bench.elf`):** Benchmarks every Zynq PS <-> PL hardware link (`AXI4-Lite GP0` `0x4000_0000`, `AXI-DMA MM2S -> HP0` `0x4040_0000`, `AXI-GPIO` `0x4120_0000`, `PS7 DDR3 + D-Cache Flush`, `UART1`, `Global Timer`).
- **`sw/all_benchmarks_suite.c` (`all_benchmarks_suite.elf`):** Runs Connection Checks -> Just PS (`-O2`) -> Just PL -> Whole System back-to-back and prints the unified comparison table directly to UART / Vitis Terminal.
- **Measured Live ZedBoard Capture (`COM14`, `N=300` via `all_benchmarks_suite/BOOT.bin`):**
  - **Conn Check:** `Magic=0x5053 (OK) | 0-DSP48=1 | GPIO_SW=0x00 | AXI-DMA=READY`
  - **Just PS Alone (`ARM -O2`):** `232.6 us` (`8b`) / `232.8 us` (`4b`) (`295/293` of `300`)
  - **Just PL Alone (`100 MHz`):** `191.0 us` (`19,106` cyc, `1.21x` vs PS) / `98.7 us` (`9,874` cyc, `2.35x` vs PS, **`1.93x`** `8b->4b`, `300/300` golden match)
  - **Whole System (`PS+DMA+PL`):** `196.7 us` (`1.18x` vs PS) / `104.3 us` (`2.23x` vs PS, `300/300` golden match, `0-DSP48`)
- **Full component size table:** See [`reports/VITIS_WORKSPACE_TABLE.md`](../reports/VITIS_WORKSPACE_TABLE.md) & [`reports/vitis_components_summary.json`](../reports/vitis_components_summary.json).

| Live `all_benchmarks_suite` Capture (`COM14`) | Vitis `Bootgen 2026.1` (`all_benchmarks_suite/BOOT.bin`) |
| :---: | :---: |
| ![Live all_benchmarks_suite COM14](board_evidence/17_zedboard_all_benchmarks_suite_live_com14.png) | ![Vitis Bootgen all_benchmarks_suite OK](screenshots/22_vitis_bootgen_all_benchmarks_suite_ok.png) |

> **SD Card Image Note:** `all_benchmarks_suite/BOOT.bin` automatically runs the `N=300` 4-way benchmark printout at boot. For interactive physical switches (`SW[7:0]`), LEDs, `tools/hil_test.py`, and the Chrome WebSerial **Walking Hologram** live UI, swap [`release/BOOT.BIN`](../release/BOOT.BIN) (`ps4_demo_app`) onto the FAT32 SD card and flip `JP7-JP11` to SD boot (`MIO[5:4] = 1`, others `0`).

### E. Prove Combined PS + PL Accelerator on Live ZedBoard (`release/BOOT.BIN` + `COM14`)
If you already booted from SD card `release/BOOT.BIN` (no `J17` JTAG cable needed), verify the live board over `J14` UART (`COM14`):
```powershell
python tools/hil_test.py --port COM14 --samples 50 --sw0-check
```
*(Close any serial monitor or Chrome WebSerial tab using `COM14` before running `hil_test.py`.)*
