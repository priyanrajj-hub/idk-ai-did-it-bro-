# 08 · Benchmarks: 4-bit vs. 8-bit, OOC PE vs. MAC & PL vs. ARM

All figures come strictly from [`reports/summary.json`](../../reports/summary.json), [`golden/results.json`](../../golden/results.json), and [`reports/BENCHMARKS.md`](../../reports/BENCHMARKS.md). Power values are Vivado 2026.1 estimates (not bench-metered watts).

![Bit-Serial Cycles & OOC Area vs Parallel MAC](../charts/bench_cycles_and_area.png)

---

## 1. 4-bit (`W4A4`) vs. 8-bit (`W8A8`) Precision Scaling

| Mode | Receive (`RX`) | Post / Prefetch | Compute (`2,308 × B`) | **Total Cycles** | Latency @ `100 MHz` | Accuracy (`N=2,947`) |
|---|---|---|---|---|---|---|
| **8-bit (`W8A8`, `SW0=1`)** | `562` | `80` | `18,464` | **`19,106`** | **`191.06 us`** | **`94.88%`** (`2,796/2,947`) |
| **4-bit (`W4A4`, `SW0=0`)** | `562` | `80` | `9,232` | **`9,874`** | **`98.74 us`** | **`95.22%`** (`2,806/2,947`) |
| **8b → 4b Ratio** | — | — | **`2.000x`** | **`1.935x`** | **`1.935x`** | Within `±0.8%` noise |

*(Compute+post only (1.991x) on cached BRAM = `18,544` vs `9,312` cycles.)*

---

## 2. Out-of-Context (OOC) 16-PE Array vs. Conventional Parallel MAC (`100 MHz`)

Built using the identical Vivado 2026.1 flow ([`vivado/tcl/compare_mac_vivado.tcl`](../../vivado/tcl/compare_mac_vivado.tcl)):

| Core (`16` lanes) | LUTs | FFs | `DSP48E1` | Dynamic Power (est.) | Total Power (est.) | `WNS` / `Fmax` |
|---|---|---|---|---|---|---|
| **Bit-Serial PE16 (Ours)** | **`578`** (`1.09%`) | `416` | **`0`** (`0%`) | **`0.007 W`** | `0.109 W` | `+6.664 ns` / `299.76 MHz` |
| **LUT-Based Parallel MAC** ([`rtl/mac_baseline_ref.v`](../../rtl/mac_baseline_ref.v), `FORCE_LUT=1`) | `1,537` (`2.89%`) | `416` | `0` | `0.021 W` | `0.123 W` | `+7.274 ns` / `366.84 MHz` |
| **DSP48-Based Parallel MAC** (`FORCE_LUT=0`) | `37` (`0.07%`) | `0` | `16` (`7.27%`) | `0.018 W` | `0.121 W` | *(DSP48)* |

**Key Area & Power Wins:**
- **`2.66x` fewer LUTs** than a multiplier-free parallel LUT-MAC (`578` vs `1,537`).
- **`3.00x` lower dynamic power** than a parallel LUT-MAC (`0.007 W` vs `0.021 W`), and **`2.57x` lower dynamic power** than a DSP48-MAC (`0.007 W` vs `0.018 W`).
- **Saves all `16` DSP48E1 slices** compared to a DSP48-MAC array (`0` vs `16`).

---

## 3. 4-Way Comparison: Pure C Code vs. Just PS vs. Just PL vs. Whole System (`PS + DMA + PL`, `COM14`, `N=300`)

*Headline full-test-set accuracy (`N = 2,947`) is **`94.88%`** (`W8A8`) / **`95.22%`** (`W4A4`); the `0.34%` 4b > 8b gap is within `±0.8%` binomial sampling noise and we do not claim 4-bit is more accurate. The earlier `50-sample` [`reports/hil.json`](../../reports/hil.json) run is retained as history.*

| Metric | **1. Pure C Alone** *(Host `-O2`)* | **2. Just PS Alone** *(ARM Cortex-A9 `-O2`)* | **3. Just PL Alone** *(`ps4_core_0 @ 100 MHz`)* | **4. Whole System** *(`PS + DMA + PL`, `BOOT.BIN`)* |
|---|---|---|---|---|
| **Source / Binary** | [`sw/c_standalone_bench.c`](../../sw/c_standalone_bench.c) + [`sw/ps4_c_infer.h`](../../sw/ps4_c_infer.h) | [`sw/ps_only_bench.c`](../../sw/ps_only_bench.c) (`ps_only_bench.elf`, `584,556` B) | [`rtl/ps4_bitserial_top.v`](../../rtl/ps4_bitserial_top.v) + [`sw/pl_only_bench.c`](../../sw/pl_only_bench.c) (`629,080` B) | [`sw/main.c`](../../sw/main.c) (`ps4_demo_app.elf` / [`release/BOOT.BIN`](../../release/BOOT.BIN)) |
| **8-bit (`W8A8`) Latency** | `12.099 us` live (`12.9502 us` JSON) | **`232.6 us`** *(Global Timer `COM14`)* | **`191.0 us`** (`19,106` cyc) | **`196.7 us`** (`DMA+PL E2E`) |
| **4-bit (`W4A4`) Latency** | `9.920 us` live (`10.1975 us` JSON) | **`232.8 us`** *(Global Timer `COM14`)* | **`98.7 us`** (`9,874` cyc) | **`104.3 us`** (`DMA+PL E2E`) |
| **8b -> 4b Speedup** | `1.27x` | **`1.00x`** *(fixed `32b` ARM ops)* | **`1.935x` E2E** (`2.000x` pure compute) | **`1.886x` E2E** (`196.7` -> `104.3 us`) |
| **Speedup vs. ZedBoard ARM PS** | Laptop x86 CPU | `1.00x` (baseline) | **`1.21x` (`8b`) / `2.35x` (`4b`)** | **`1.18x` (`8b`) / `2.23x` (`4b`)** |
| **Golden-reference accuracy on the first 300 vectors (subset)** | `295/300` (`98.33%`) / `293/300` (`97.67%`) | `295/300` (`98.33%`) / `293/300` (`97.67%`) | `295/300` / `293/300` (`0` mismatches) | `295/300` / `293/300` (**`300/300`** golden match in both modes) |
| **Headline Accuracy (`N=2,947`) & Hardware** | Laptop CPU | PS7 only (`1.539 W` est.) | **`94.88%` / `95.22%` (`0/5,894` Verilator mismatch)**, `0/220` DSP48, `WNS +1.413 ns` | **`0 / 220` DSP48**, `2,879` LUT (`5.41%`), `1.757 W` est. (`0.071 W` PL) |

**Key Takeaways:**
- Even at `100 MHz` vs. the ARM's `666.67 MHz` (`6.67x` slower clock), the `16-PE` bit-serial PL beats ARM C **`1.21x` (`8b`)** and **`2.35x` (`4b`)** (and **`1.18x` / `2.23x` end-to-end with DMA**).
- Flipping `SW0` gives `0` speedup on the `32-bit` ARM CPU (`232.6` vs `232.8 us`), whereas the bit-serial PL halves compute cycles (`1.935x` E2E / `2.000x` pure compute). See [`reports/VITIS_WORKSPACE_TABLE.md`](../../reports/VITIS_WORKSPACE_TABLE.md) and [`reports/benchmarks_n300.json`](../../reports/benchmarks_n300.json).
