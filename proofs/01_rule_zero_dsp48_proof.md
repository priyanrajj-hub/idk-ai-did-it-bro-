# Proof 01 — Zero DSP48E1 & Zero Hardware Multipliers

- **Vivado Post-Implementation (`reports/utilization.rpt`):** `DSP48E1 = 0 / 220 (0.0%)`
- **Yosys `Yosys 0.71+140` `synth_xilinx` (`reports/yosys_synth_summary.json`):** `DSP48E1 = 0`
- **Construction Guarantee:** No `*` operator on any data signal across all 5 PL modules; `(* use_dsp = "no" *)` annotated on `bit_serial_pe_array` & `post_proc_argmax`; Tcl hard gate exits non-zero if `DSP48 != 0`.
- **Out-of-Context 16-PE Comparison (`data/01_dsp48_and_ooc_comparison.csv`):**
  - Bit-Serial PE16 (Ours): `578` LUTs, `0` DSP48E1, `0.007 W` dyn power
  - Parallel LUT-MAC (`FORCE_LUT=1`): `1537` LUTs (`2.66x`), `0.021 W` dyn (`3.0x`)
  - Parallel DSP-MAC (`FORCE_LUT=0`): `37` LUTs, `16` forbidden DSP48E1 slices, `0.018 W` dyn

## Vivado 2026.1 GUI Proof (`DSPs = 0 / 220`)
![Vivado DSP 0/220 and Timing Summary](../docs/screenshots/18_vivado_dsp0_and_timing_combined.png)
