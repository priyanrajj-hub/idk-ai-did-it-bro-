# 07 · Vivado 2026.1 Post-Implementation Utilization, Timing & Power

Generated cleanly from [`vivado/tcl/build_bd_and_impl.tcl`](../../vivado/tcl/build_bd_and_impl.tcl) targeting **Digilent ZedBoard (`xc7z020clg484-1`)** at **`100 MHz` PL clock** (`FCLK_CLK0`). Official pin constraints: [`vivado/xdc/zedboard_ps4.xdc`](../../vivado/xdc/zedboard_ps4.xdc) (derived from Digilent `Zedboard-Master.xdc`).

---

## 1. Full SoC Post-Implementation Results ([`reports/summary.json`](../../reports/summary.json))

| Resource / Metric | Used | Available | Utilization / Margin | Gate Status |
|---|---|---|---|---|
| **Slice LUTs** | **`2,879`** | `53,200` | **`5.41%`** | [x] PASS |
| **Slice Registers (FF)** | **`2,701`** | `106,400` | **`2.54%`** | [x] PASS |
| **Block RAM (`36 Kb` eq.)** | **`24.5`** | `140` | **`17.5%`** | [x] PASS |
| **`DSP48E1` Slices** | **`0`** | `220` | **`0.00%`** | [x] PASS |
| **Inferred Latches** | **`0`** | — | `0` | [x] PASS |
| **Worst Negative Slack (`WNS`)** | **`+1.413 ns`** | — | `TNS = 0.000 ns` | [x] PASS |
| **Worst Hold Slack (`WHS`)** | **`+0.030 ns`** | — | — | [x] PASS |
| **Estimated `Fmax`** | **`116.46 MHz`** | — | `1000 / (10.0 - 1.413)` | [x] PASS |
| **Critical Warnings (Synth / Impl)** | **`0 / 0`** | — | — | [x] PASS |
| **DRC Errors** | **`0`** | — | — | [x] PASS |
| **Total On-Chip Power** *(Vivado est.)* | **`1.757 W`** | — | Dynamic `1.610 W`, Static `0.147 W`, PS7 `1.539 W`, **PL-only dyn `0.071 W`** | [x] REPORTED |

---

## 2. Verbatim Report Extracts

### [`reports/utilization.rpt`](../../reports/utilization.rpt)
```text
| Slice LUTs        | 2879 | 0 | 0 |  53200 |  5.41 |
| Slice Registers   | 2701 | 0 | 0 | 106400 |  2.54 |
| Register as Latch |    0 | 0 | 0 | 106400 |  0.00 |
| Block RAM Tile    | 24.5 | 0 | 0 |    140 | 17.50 |
| DSPs              |    0 | 0 | 0 |    220 |  0.00 |
```

### [`reports/timing_summary.rpt`](../../reports/timing_summary.rpt)
```text
    WNS(ns)      TNS(ns)  TNS Failing Endpoints  TNS Total Endpoints      WHS(ns)
      1.413        0.000                      0                 8645        0.030
All user specified timing constraints are met.
```

---

## 3. Independent Yosys `synth_xilinx` Cross-Check ([`reports/yosys_synth_summary.json`](../../reports/yosys_synth_summary.json))

| Module (`Yosys 0.71+140`) | LUT | FF | BRAM36 | BRAM18 | `DSP48E1` | Latches |
|---|---|---|---|---|---|---|
| `ps4_bitserial_top` | `2,014` | `805` | `9` | `11` | **`0`** | **`0`** |
| `bit_serial_pe_array` (`16` PEs) | `866` | `416` | `0` | `0` | **`0`** | **`0`** |
| `mac_baseline_lut` (ref only) | `2,653` | `416` | `0` | `0` | **`0`** | **`0`** |
| `mac_baseline_dsp` (ref only) | `2` | `0` | `0` | `0` | `16` | **`0`** |

Raw reports: [`reports/utilization.rpt`](../../reports/utilization.rpt), [`reports/timing_summary.rpt`](../../reports/timing_summary.rpt), [`reports/power.rpt`](../../reports/power.rpt), [`reports/drc.rpt`](../../reports/drc.rpt), [`reports/methodology.rpt`](../../reports/methodology.rpt).

---

## 4. Live Vivado 2026.1 GUI Screenshots (Floorplan, Timing & Power)

| Implemented Device Floorplan & Timing (`WNS +1.413 ns`) | Power Summary (`1.757 W` Total, `PS7 = 1.539 W`) |
|---|---|
| ![Vivado Implemented Device Floorplan and Timing Summary](../screenshots/16_vivado_impl_device_timing_1413ns.png) | ![Vivado Power Summary 1.757 W](../screenshots/19_vivado_power_summary_1757w.png) |

| Combined `DSP48 = 0 / 220` + Timing Proof |
|---|
| ![Vivado DSP48 0/220 and Timing Summary](../screenshots/18_vivado_dsp0_and_timing_combined.png) |
