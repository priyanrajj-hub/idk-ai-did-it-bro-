# Separate Proof Repository Index (`proofs/`)

Generated automatically on `2026-12-19 16:59:27` from measured artifacts (`tools/gen_final_report.py`). Every hackathon rule, PS 4 outcome, and Review 2/3 rubric item has its own standalone proof file:

| Proof File | Covers | Machine Data | Status |
|---|---|---|---|
| [01_rule_zero_dsp48_proof.md](01_rule_zero_dsp48_proof.md) | Hard Rule 1: 0 DSP48E1, zero `*`, `use_dsp="no"`, MAC comparison | `data/01_dsp48_and_ooc_comparison.csv` | **DONE** |
| [02_rule_ps_pl_5_modules.md](02_rule_ps_pl_5_modules.md) | Hard Rule 2: PS vs PL boundary & 5 mandatory PL modules | — | **DONE** |
| [03_rule_self_checking_verification.md](03_rule_self_checking_verification.md) | Hard Rule 3: 5/5 module TBs + 2,947x2 RTL parity + `TVALID`/`TREADY` stalls | `data/03_sim_results_table.csv` | **DONE** |
| [04_rule_100mhz_timing_no_latches.md](04_rule_100mhz_timing_no_latches.md) | Hard Rule 4: 100 MHz `WNS >= 0`, `TNS = 0`, `0` latches, post-impl SDF timing sim | — | **DONE** |
| [05_rule_benchmarks_and_power.md](05_rule_benchmarks_and_power.md) | Hard Rule 5: Utilization %, Fmax, PL vs ARM, OOC LUT/power vs MAC | `data/05_benchmarks_summary.json` | **DONE / HIL: PENDING-ON-BOARD** |
| [06_ps4_4bit_vs_8bit_speedup_and_accuracy.md](06_ps4_4bit_vs_8bit_speedup_and_accuracy.md) | PS 4 Expected Outcome: `SW0` 4b vs 8b cycles (`19,106` vs `9,874`) & accuracy | — | **DONE** |
| [07_ps4_golden_and_26b_acc_proof.md](07_ps4_golden_and_26b_acc_proof.md) | Power-of-two QAT (`W8A8`/`W4A4`) + 26-bit overflow proof (`561*128*128`) | — | **DONE** |
| [08_review2_rubric_proof.md](08_review2_rubric_proof.md) | Review 2 (25 marks) complete criterion mapping | — | **DONE** |
| [09_review3_rubric_and_hil_status.md](09_review3_rubric_and_hil_status.md) | Review 3 (60 marks) mapping, `.bit`/`.elf`/`BOOT.BIN`, HIL run status | — | **PENDING-ON-BOARD** |
| [10_website_and_imu_validation_proof.md](10_website_and_imu_validation_proof.md) | Single-source `metrics.json`, `/api/infer` 2,947 test, WebSerial, IMU extractor error | — | **DONE** |
