# Documentation Index (`docs/`)

Central navigation hub for **PS 4: MAC-Free Bit-Serial Neural Computation Engine** on Digilent ZedBoard (`XC7Z020-CLG484-1`, `100 MHz` PL clock, `0 / 220` `DSP48E1`). All headline figures reflect the canonical `N=300` on-board benchmark (`COM14`), full-test `N=2,947` golden parity, and Vivado `2026.1` post-implementation reports.

- **Project Overview:** [`README.md`](../README.md)
- **Live WebSerial Dashboard:** https://ps4-judge-rag.vercel.app
- **Full IEEE-Style Report:** [`reports/PS4_ZedRush_Final_Report.pdf`](../reports/PS4_ZedRush_Final_Report.pdf) · [`reports/FINAL_REPORT.md`](../reports/FINAL_REPORT.md)
- **Presentation Deck (7 slides):** [`docs/PS4_ZedRush_Review3.pptx`](PS4_ZedRush_Review3.pptx)
- **Live `SW0` Toggle Video:** [`docs/board_evidence/demo_sw0_live_toggle.mp4`](board_evidence/demo_sw0_live_toggle.mp4)

---

## Judge Guides (`docs/guides/`)

| Guide | Topic | Key Reference |
|---|---|---|
| [`00_START_HERE_JUDGES.md`](guides/00_START_HERE_JUDGES.md) | Master judge entry hub & rubric navigation | Single-source links to all reports |
| [`START_HERE.md`](guides/START_HERE.md) | One-page summary & measured headline metrics | Fast orientation for evaluators |
| [`01_PROBLEM_STATEMENT_COMPLIANCE.md`](guides/01_PROBLEM_STATEMENT_COMPLIANCE.md) | Hard rules 1–6 & Review 1–3 rubric mapping | Rule 2 honestly marked `PARTIAL` |
| [`02_ARCHITECTURE_AND_5_MODULES.md`](guides/02_ARCHITECTURE_AND_5_MODULES.md) | 5 mandatory PL modules, bit-widths & cycle model | `19,106` (8b) / `9,874` (4b) cycles |
| [`03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md`](guides/03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md) | Inputs, data formats, AXI4-Lite map & outputs | DDR3 -> AXI-DMA -> PL -> UART `@JSON` |
| [`04_GOLDEN_MODEL_AND_ACCURACY.md`](guides/04_GOLDEN_MODEL_AND_ACCURACY.md) | UCI HAR `561->64->6`, QAT & 26-bit proof | Float `94.67%`, `W8A8` `94.88%`, `W4A4` `95.22%` |
| [`05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md`](guides/05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md) | Zero-multiplier RTL & synthesis proofs | Vivado & Yosys `0 / 220` `DSP48E1` |
| [`06_VERIFICATION_AND_WAVEFORMS.md`](guides/06_VERIFICATION_AND_WAVEFORMS.md) | Self-checking TBs, Verilator parity & waveforms | `2,947 x 2 = 5,894`, `0` mismatches |
| [`07_VIVADO_UTILIZATION_TIMING_POWER.md`](guides/07_VIVADO_UTILIZATION_TIMING_POWER.md) | Utilization, timing closure & power estimates | `WNS +1.413 ns`, `Fmax 116.46 MHz` |
| [`08_BENCHMARKS_AND_MAC_COMPARISON.md`](guides/08_BENCHMARKS_AND_MAC_COMPARISON.md) | `N=300` COM14 benchmarks & OOC MAC comparison | PL `1.21x`/`2.35x` vs ARM; `2.66x` LUT vs MAC |
| [`09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md`](guides/09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | Physical board photos, UART logs & switch guide | `SW0`, `SW[7:1]`, `BTNs`, `LD[7:0]` |
| [`10_LIMITATIONS_AND_HONEST_TRADEOFFS.md`](guides/10_LIMITATIONS_AND_HONEST_TRADEOFFS.md) | Honest limitations, caveats & `v2-upgrade` notes | Scalar C baseline, BRAM init weights, IMU demo |
| [`11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md`](guides/11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md) | Q&A defense sheet & full acronym glossary | Expanded hardware/ML terms |
| [`12_PS_PL_PARTITION_AND_TEAM_PLAN.md`](guides/12_PS_PL_PARTITION_AND_TEAM_PLAN.md) | PS vs PL boundary & team workstream split | Priyanraj J & Mahadevan MS |
| [`13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`](guides/13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md) | Reproduction commands & prebuilt release binaries | `BOOT.BIN`, `.bit`, `.xsa`, `.elf`, SHA-256 |

---

## Operational & Audit Guides (`docs/`)

| Document | Purpose |
|---|---|
| [`HARDWARE_BRINGUP.md`](HARDWARE_BRINGUP.md) | Jumper settings, JTAG/SD boot, COM port bring-up & troubleshooting |
| [`JUDGE_DEMO_SCRIPT.md`](JUDGE_DEMO_SCRIPT.md) | 60-second browser click path & 3-minute live ZedBoard demo script |
| [`QA_CHEATSHEET.md`](QA_CHEATSHEET.md) | Deep technical defense notes (DSP=0, DMA overhead, QAT, CDC/timing) |
| [`ARM_BASELINE_AUDIT.md`](ARM_BASELINE_AUDIT.md) | Factual fairness audit of the ARM Cortex-A9 `-O2` C baseline |

---

## Visual Artifacts & Evidence Folders

| Folder / File | Contents |
|---|---|
| [`block_diagram.png`](block_diagram.png) | System architecture & 5-module PL diagram ([`.mmd`](block_diagram.mmd), [`.svg`](block_diagram.svg)) |
| [`charts/`](charts/) | Accuracy and cycle/area comparison plots (`bench_accuracy.png`, `bench_cycles_and_area.png`) |
| [`board_evidence/`](board_evidence/README.md) | Physical ZedBoard photos, live `COM14` captures, Vercel UI screenshots & `SW0` video |
| [`screenshots/`](screenshots/README.md) | Vivado `2026.1` block design, timing, DSP=0, power, HW Manager & Vitis screenshots |
| [`waveforms/`](waveforms/) | `xsim` overview/transition renders, `waveform_4b_vs_8b.png`, `.wcfg`, `.gtkw` & scripts |
| [`PS4_ZedRush_Review3.pptx`](PS4_ZedRush_Review3.pptx) | Final 7-slide Review 3 presentation deck |

---

## Related Verification & Release Indexes

- **Standalone Rule Proofs:** [`proofs/README.md`](../proofs/README.md) (`01`..`10` proof files + CSV/JSON data)
- **Machine-Readable Reports:** [`reports/summary.json`](../reports/summary.json), [`reports/benchmarks_n300.json`](../reports/benchmarks_n300.json), [`reports/sim_results.json`](../reports/sim_results.json), [`reports/yosys_synth_summary.json`](../reports/yosys_synth_summary.json), [`reports/BENCHMARKS.md`](../reports/BENCHMARKS.md), [`reports/VITIS_WORKSPACE_TABLE.md`](../reports/VITIS_WORKSPACE_TABLE.md)
- **Golden Model & Release Files:** [`golden/README.md`](../golden/README.md), [`golden/results.json`](../golden/results.json), [`release/README.md`](../release/README.md)
- **RTL Modules:** [`rtl/README.md`](../rtl/README.md)
- **Superseded History (read-only audit):** `archive/` (excluded from active RAG index and current metrics)
