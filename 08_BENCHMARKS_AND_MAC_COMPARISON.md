# 08 · Benchmarks: 4-bit vs. 8-bit, OOC PE vs. MAC & PL vs. ARM

All figures come strictly from [`reports/summary.json`](reports/summary.json), [`golden/results.json`](golden/results.json), and [`reports/BENCHMARKS.md`](reports/BENCHMARKS.md). Power values are Vivado 2026.1 estimates (not bench-metered watts).

![Bit-Serial Cycles & OOC Area vs Parallel MAC](docs/charts/bench_cycles_and_area.png)

---

## 1. 4-bit (`W4A4`) vs. 8-bit (`W8A8`) Precision Scaling

| Mode | Receive (`RX`) | Post / Prefetch | Compute (`2,308 × B`) | **Total Cycles** | Latency @ `100 MHz` | Accuracy (`N=2,947`) |
|---|---|---|---|---|---|---|
| **8-bit (`W8A8`, `SW0=1`)** | `562` | `80` | `18,464` | **`19,106`** | **`191.06 us`** | **`94.88%`** (`2,796/2,947`) |
| **4-bit (`W4A4`, `SW0=0`)** | `562` | `80` | `9,232` | **`9,874`** | **`98.74 us`** | **`95.22%`** (`2,806/2,947`) |
| **8b → 4b Ratio** | — | — | **`2.000x`** | **`1.935x`** | **`1.935x`** | Within `±0.8%` noise |

*(Compute + post only on cached BRAM = `18,544` vs `9,312` cycles, **`1.991x`**.)*

---

## 2. Out-of-Context (OOC) 16-PE Array vs. Conventional Parallel MAC (`100 MHz`)

Built using the identical Vivado 2026.1 flow ([`vivado/tcl/compare_mac_vivado.tcl`](vivado/tcl/compare_mac_vivado.tcl)):

| Core (`16` lanes) | LUTs | FFs | `DSP48E1` | Dynamic Power (est.) | Total Power (est.) | `WNS` / `Fmax` |
|---|---|---|---|---|---|---|
| **Bit-Serial PE16 (Ours)** | **`578`** (`1.09%`) | `416` | **`0`** (`0%`) | **`0.007 W`** | `0.109 W` | `+6.664 ns` / `299.76 MHz` |
| **LUT-Based Parallel MAC** ([`rtl/mac_baseline_ref.v`](rtl/mac_baseline_ref.v), `FORCE_LUT=1`) | `1,537` (`2.89%`) | `416` | `0` | `0.021 W` | `0.123 W` | `+7.274 ns` / `366.84 MHz` |
| **DSP48-Based Parallel MAC** (`FORCE_LUT=0`) | `37` (`0.07%`) | `0` | `16` (`7.27%`) | `0.018 W` | `0.121 W` | *(DSP48)* |

**Key Area & Power Wins:**
- **`2.66x` fewer LUTs** than a multiplier-free parallel LUT-MAC (`578` vs `1,537`).
- **`3.00x` lower dynamic power** than a parallel LUT-MAC (`0.007 W` vs `0.021 W`), and **`2.57x` lower dynamic power** than a DSP48-MAC (`0.007 W` vs `0.018 W`).
- **Saves all `16` DSP48E1 slices** compared to a DSP48-MAC array (`0` vs `16`).

---

## 3. PL vs. ARM Cortex-A9 (`-O2`) Single-Inference Latency

- **PL hardware latency (exact cycle counter @ `100 MHz`):**
  - `8-bit (W8A8)`: **`191.06 us`** (`19,106` cycles)
  - `4-bit (W4A4)`: **`98.74 us`** (`9,874` cycles)
- **ARM Cortex-A9 `-O2` PS baseline (calibrated ZedBoard capture [`reports/hil.json`](reports/hil.json) on `COM14`, `50/50` bit-exact):** **`232.7 us`** (`8-bit`), **`233.0 us`** (`4-bit`). End-to-end `DMA + PL` = **`196.6 us`** (`8b`) / **`104.3 us`** (`4b`), showing only `5.6 us` DMA overhead!
- **Measured PL Speedup vs. ARM `-O2` C:** **`1.22x`** in 8-bit mode (`232.7 / 191.0`) and **`2.36x`** in 4-bit mode (`233.0 / 98.7`), alongside **`2.66x` fewer LUTs** and **`3.00x` lower dynamic power** vs. a LUT-MAC baseline. See standalone Vitis builds in [`docs/VITIS_PS_PL_C_BENCHMARKS.md`](docs/VITIS_PS_PL_C_BENCHMARKS.md).
