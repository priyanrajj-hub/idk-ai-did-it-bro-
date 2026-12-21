# Start Here — Zed Rush PS 4: MAC-Free Bit-Serial Neural Engine

**One-Sentence Summary:** We classify six human activities (`WALKING`, `WALKING_UPSTAIRS`, `WALKING_DOWNSTAIRS`, `SITTING`, `STANDING`, `LAYING`) from smartphone motion data on a **Digilent ZedBoard** **FPGA** (**Field-Programmable Gate Array**) using **0** **DSP48E1** (**Digital Signal Processing 48-bit E1**) hardware multiplier slices and switching runtime precision live with slide switch **`SW0`**.

**Team:** PRIYANRAJ J (`CCE25020`) & MAHADEVAN MS (`CCE25004`) — Amrita Chennai Zed Rush (19–20 Dec 2026)

---

## Measured Headline Numbers (Zero Guessed Metrics)

| Metric | Measured Result | Authoritative Source |
|---|---|---|
| **Hardware Multipliers (`DSP48E1`)** | **`0 / 220` (`0.00%`)** in Vivado & Yosys | `reports/summary.json`, `reports/yosys_synth_summary.json` |
| **8-bit (`W8A8`, `SW0 = 1`) Accuracy & Latency** | **`94.88%`** (`2,796/2,947`) in **`19,106` cycles** (`191.06 us` @ `100 MHz`) | `golden/results.json`, `reports/summary.json` |
| **4-bit (`W4A4`, `SW0 = 0`) Accuracy & Latency** | **`95.22%`** (`2,806/2,947`) in **`9,874` cycles** (`98.74 us` @ `100 MHz`) | `golden/results.json`, `reports/summary.json` |
| **8-bit to 4-bit Speedup** | **`1.935x` end-to-end** (`1.991x` compute+post, `2.000x` pure compute) | [`golden/results.json`](../../golden/results.json) |
| **RTL-vs-Python Parity** | **`0` mismatches** across `2,947 x 2 = 5,894` Verilator inferences | `reports/sim/verilator_2947_full.log` |
| **100 MHz Timing Closure & Fit** | **`WNS = +1.413 ns` (`Fmax = 116.46 MHz`)**, `2,879` **LUT**s (`5.41%`), `0` latches | `reports/timing_summary.rpt`, `reports/utilization.rpt` |
| **Area/Power vs. Parallel MAC (OOC 16-PE)** | Bit-Serial **`578` LUTs / `0.007 W`** vs. LUT-MAC **`1,537` LUTs (`2.66x`) / `0.021 W` (`3.0x`)** | `reports/ooc_bitserial_pe16_*.rpt`, `reports/ooc_mac_lut16_*.rpt` |

---

## Where To Go Next (Pick Your Goal)

- **Judge Entry Hub (`00`..`13` guides):** [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md)
- **Inspect prebuilt FPGA/ARM binaries (`BOOT.BIN`, `.bit`, `.elf`, `.xsa`):** [`release/README.md`](../../release/README.md)
- **Check every PDF rule & rubric item to its proof file:** [`01_PROBLEM_STATEMENT_COMPLIANCE.md`](01_PROBLEM_STATEMENT_COMPLIANCE.md) & [`proofs/README.md`](../../proofs/README.md)
- **Plug in and demo on the physical ZedBoard:** [`docs/HARDWARE_BRINGUP.md`](../HARDWARE_BRINGUP.md) & [`docs/board_evidence/README.md`](../board_evidence/README.md)
- **Run a 60-second or 3-minute live demo for judges:** [`docs/JUDGE_DEMO_SCRIPT.md`](../JUDGE_DEMO_SCRIPT.md)
- **Standalone Vitis PS, PL & C benchmarks:** [`08_BENCHMARKS_AND_MAC_COMPARISON.md`](08_BENCHMARKS_AND_MAC_COMPARISON.md) & [`reports/VITIS_WORKSPACE_TABLE.md`](../../reports/VITIS_WORKSPACE_TABLE.md)
- **Read honest limitations & ARM baseline audit:** [`10_LIMITATIONS_AND_HONEST_TRADEOFFS.md`](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md) & [`docs/ARM_BASELINE_AUDIT.md`](../ARM_BASELINE_AUDIT.md)
- **Full acronym glossary & judge Q&A:** [`11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md`](11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md) & [`docs/QA_CHEATSHEET.md`](../QA_CHEATSHEET.md)
- **Two web apps explained (`app/` local Verilator studio vs. `judge_rag/` Vercel workbench):** [`README.md`](../../README.md)
