# 05 · Zero DSP48E1 & Zero Hardware Multiplier Proof

**Rule 1 (Mandatory Hard Rule):** *"Zero DSP48E1 and no hardware multipliers: never write `*` on data signals, add `(* use_dsp = "no" *)` on adders/accumulators, and prove `0` DSP in the synthesis report."*

---

## 1. Independent Tool Proofs

| Tool / Report | Target | `DSP48E1` Used | Available | Inferred Latches | Status |
|---|---|---|---|---|---|
| **Vivado 2026.1 Post-Implementation** ([`reports/utilization.rpt`](../../reports/utilization.rpt)) | Full SoC `ps4_system_wrapper` | **`0`** | `220` | **`0`** | [x] PASS |
| **Vivado 2026.1 OOC Synthesis** ([`reports/ooc_bitserial_pe16_util.rpt`](../../reports/ooc_bitserial_pe16_util.rpt)) | `bit_serial_pe_array` (`16` PEs) | **`0`** | `220` | **`0`** | [x] PASS |
| **Yosys `Yosys 0.71+140` `synth_xilinx`** ([`reports/yosys_synth_summary.json`](../../reports/yosys_synth_summary.json)) | `ps4_bitserial_top` | **`0`** | — | **`0`** | [x] PASS |
| **Yosys `synth_xilinx`** ([`reports/yosys_synth_summary.json`](../../reports/yosys_synth_summary.json)) | `bit_serial_pe_array` | **`0`** | — | **`0`** | [x] PASS |
| **Live Hardware Register & LED** ([`rtl/axi_demo_if.v`](../../rtl/axi_demo_if.v)) | `STATUS[4]` & `LD7` | `1` (`0-DSP` flag) | — | — | [x] LIT (note: static build-time flag) |

### Verbatim Extract from [`reports/utilization.rpt`](../../reports/utilization.rpt)
```text
| Site Type         | Used | Fixed | Prohibited | Available | Util% |
| Slice LUTs        | 2879 |     0 |          0 |     53200 |  5.41 |
| Slice Registers   | 2701 |     0 |          0 |    106400 |  2.54 |
| Register as Latch |    0 |     0 |          0 |    106400 |  0.00 |
| Block RAM Tile    | 24.5 |     0 |          0 |       140 | 17.50 |
| DSPs              |    0 |     0 |          0 |       220 |  0.00 |
```

---

## 2. Construction Guarantees in RTL (`rtl/`)

- **Explicit `(* use_dsp = "no" *)` directives** on `ps4_bitserial_top`, `bit_serial_pe_array` (`acc_reg`, `acc_add`, `acc_sub`, `acc_next`), and `post_proc_argmax` (`sum_wide`).
- **Zero `*` operator on any data signal** across all 5 PL modules (only static compile-time parameter bus widths like `PE_COUNT*8-1` exist).
- **Automated build gate** in [`vivado/tcl/build_bd_and_impl.tcl`](../../vivado/tcl/build_bd_and_impl.tcl) fails non-zero immediately if post-synth or post-impl `DSP48 != 0` or `LATCHES != 0`.
- Full detailed proof: [`proofs/01_rule_zero_dsp48_proof.md`](../../proofs/01_rule_zero_dsp48_proof.md) and [`reports/dsp_check.txt`](../../reports/dsp_check.txt).

*(Comparison core [`rtl/mac_baseline_ref.v`](../../rtl/mac_baseline_ref.v) is strictly **out-of-context only** and is **never** included in the ZedBoard bitstream.)*

---

## 3. Live Vivado 2026.1 GUI Proof (`DSPs = 0 / 220` + `WNS +1.413 ns`)

![Vivado 2026.1 DSP 0/220 and Timing Summary Combined Proof](../screenshots/18_vivado_dsp0_and_timing_combined.png)

![Vivado 2026.1 Synth Utilization DSP 0/220 and Reports Panel](../screenshots/17_vivado_synth_dsp0_reports.png)
