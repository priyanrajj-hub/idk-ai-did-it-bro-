# ARM Cortex-A9 `-O2` C Baseline Fairness Audit (`docs/ARM_BASELINE_AUDIT.md`)

This read-only factual audit inspects [`sw/main.c`](../sw/main.c) (`arm_baseline_infer`), [`sw/ps4_c_infer.h`](../sw/ps4_c_infer.h) (`ps4_c_infer`), [`sw/all_benchmarks_suite.c`](../sw/all_benchmarks_suite.c) (`bench_ps_only`), [`sw/build_sw.py`](../sw/build_sw.py), and the compiled Vitis `2026.1` workspace (`C:\ps4_vitis_all_ws`). **No RTL, C source, bitstream, or benchmark numbers were altered.**

---

## 1. Observed Build, Cache, Memory & Code Facts

| Audit Dimension | Observed Implementation Detail | Evidence Source |
|---|---|---|
| **Compiler Optimization Level** | **`-O2`** explicitly configured via `USER_COMPILE_OPTIMIZATION_LEVEL "-O2"` | `C:\ps4_vitis_all_ws\all_benchmarks_suite\src\UserConfig.cmake:67`, `sw/build_sw.py:68` |
| **Exact GCC Command-Line Flags** | `arm-none-eabi-gcc.exe ... -DSDT -mcpu=cortex-a9 -mfpu=vfpv3 -mfloat-abi=hard ... -Wall -Wextra -O2 -g3` *(uses VFPv3 floating-point ABI; NO `-mfpu=neon` or `-ftree-vectorize` / `-O3` flags)* | `C:\ps4_vitis_all_ws\all_benchmarks_suite\build\compile_commands.json` |
| **L1 & L2 Caches (`standalone BSP`)** | **Enabled in BSP startup (`boot.S`)** before `main()`: MMU + L1 I-cache + L1 D-cache (`CRValMmuCac = 0b01000000000101`), PL310 L2 cache (`L2CCCrtl`), flow/branch prediction (`SCTLR` bit `11`), and D-side + L2 prefetch hints (`ACTLR` bits `2,1`). Only TX DMA buffer flush (`Xil_DCacheFlushRange`) runs in `sw/main.c:135`; caches stay active during ARM compute. | `C:\ps4_vitis_all_ws\ps4_zed_plat\...\boot.S:121,292-295,352-376`, `sw/main.c:135` |
| **Memory Placement (DDR vs OCM)** | Linker script places `.text`, `.rodata` (`static const` `PS4_W1_8B`, `PS4_W1_4B`, `PS4_TEST_X_*` in `sw/model_data.h`), `.data`, and `.bss` in **`ps7_ddr_0_memory_0`** (`0x100000`, 512 MB DDR3) rather than 192 KB On-Chip Memory **`ps7_ram_0_memory_0`** (`0x0`). | `C:\ps4_vitis_all_ws\all_benchmarks_suite\src\lscript.ld:17,19,31-67,236-243`, `sw/model_data.h` |
| **Inner Loop `volatile` Usage** | **Zero `volatile` in MAC loops:** `acc += (int32_t)x_vec[i] * (int32_t)w_row[i];` uses plain registers/stack `h1[64]`. `volatile` appears only once on the returned class/sink (`sw/main.c:281`, `sw/all_benchmarks_suite.c:32`) to stop `-O2` from eliminating dead calls across timed loops. | `sw/main.c:173-215,281`, `sw/ps4_c_infer.h:27-60`, `sw/all_benchmarks_suite.c:32` |
| **Hardware Timer Calibration** | Zynq-7000 Cortex-A9 Global Timer ticks at `PS4_GTIMER_HZ = CPU_CLK / 2 = 333.33 MHz` (`3.00 ns/tick`, fixing Vitis SDT `COUNTS_PER_SECOND` `4x` bug). | `sw/main.c:26-32`, `sw/all_benchmarks_suite.c:41-49` |

---

## 2. Effective ARM Cycles per MAC Calculation (`N=300` Suite)

- **Network MAC count (`561 -> 64 -> 6`):**
  $$(561 \times 64) + (64 \times 6) = 35{,}904 + 384 = \mathbf{36{,}288\text{ MACs}}$$
- **Measured CPU latency (`all_benchmarks_suite`, `COM14`, `N=300` at $f_{\text{CPU}} = 666.6667\text{ MHz}$):**
  - **8-bit (`W8A8`):** $232.6\text{ \mu s} \implies 232.6 \times 666.6667 = \mathbf{155{,}067\text{ CPU cycles}} \implies \mathbf{4.273\text{ cycles/MAC}}$
  - **4-bit (`W4A4`):** $232.8\text{ \mu s} \implies 232.8 \times 666.6667 = \mathbf{155{,}200\text{ CPU cycles}} \implies \mathbf{4.277\text{ cycles/MAC}}$

---

## 3. Factual Fairness Findings (What Could Make ARM Faster vs. What Is Fair)

1. **Fair baseline aspects:** Compiler optimization (`-O2`), L1 I/D caches (`32 KB` each), PL310 L2 cache (`512 KB`), branch prediction, and prefetching are **all enabled**; no `volatile` slows inner loops; and both PS and PL read inputs from DDR3 (`ps7_ddr_0`).
2. **Flagged asymmetry factors (factual caveats):**
   - **Scalar C vs. ARM SIMD (`NEON` / `SMLAD`):** Compiled with `-mfpu=vfpv3` (no `-mfpu=neon`) and written as portable scalar C (`int8_t` loads -> `int32_t` MAC) without ARM NEON (`vmlal.s8`) or dual-MAC `smlad` intrinsics. An aggressively hand-tuned NEON kernel could cut the `~4.27 cycles/MAC` baseline significantly on a single Cortex-A9 core.
   - **No OCM weight pinning:** `W1_8B` (`~35.1 KB`) + `W1_4B` live in cached DDR3 `.rodata` rather than explicitly pinned in `192 KB` OCM (`ps7_ram_0`), although most working weights stay resident in the `512 KB` L2 cache during the `300`-vector loop (after a single warmup sample on `sw/all_benchmarks_suite.c:35`).
   - **Per-sample timer read inside timed loop:** Both `sw/all_benchmarks_suite.c:41-43` (`bench_ps_only`) and `sw/main.c:280-282` read `XTime_GetTime(&t0 / &t1)` around each individual sample rather than once around the batch, adding minor per-vector MMIO/timer overhead equally to the `t0..t1` measurement.
   - **32-bit datapath on ARM in `W4A4` mode:** ARM still executes `int8_t` loads and `32-bit` multiplies in 4-bit mode (`232.8 us` vs `232.6 us`), getting zero precision speedup compared to the bit-serial PL (`19,106` -> `9,874` cycles).
