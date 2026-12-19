# Documentation Index (`docs/README.md`)

**What this folder holds:** Architecture diagrams, plain-English guides, hardware bring-up manuals, benchmark scripts, board evidence, and the final 7-slide presentation for **PS 4: MAC-Free Bit-Serial Neural Computation Engine**.

---

## Quick Navigation

| Document | Best For |
|---|---|
| [`../START_HERE.md`](../START_HERE.md) | 60-second overview of headline measured numbers & repo entry points |
| [`EVIDENCE_MAP.md`](EVIDENCE_MAP.md) | Direct mapping from every PDF rule and Review 1/2/3 rubric item to proof files |
| [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) | Honest engineering caveats (`1.935x` overhead, vectorless power confidence, timer calibration) |
| [`JUDGE_DEMO_SCRIPT.md`](JUDGE_DEMO_SCRIPT.md) | Exact 60-second click path & 3-minute live demo + speaking script |
| [`GLOSSARY.md`](GLOSSARY.md) | Full forms & plain-English definitions of every acronym |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | 5-module PL pipeline, bit-width tables, cycle formula & AXI4-Lite register map |
| [`CYCLE_COUNT.md`](CYCLE_COUNT.md) | Exact reconciliation between `19,106`/`9,874` (E2E) vs. `18,544`/`9,312` (compute+post) |
| [`AUDIT.md`](AUDIT.md) | Phase A adversarial verification & reconciliation log |
| [`HARDWARE_BRINGUP.md`](HARDWARE_BRINGUP.md) | Step-by-step physical ZedBoard jumpers, `BOOT.BIN`/JTAG boot & troubleshooting |
| [`board_evidence/README.md`](board_evidence/README.md) | Real ZedBoard photos, UART `COM14` captures, WebSerial proof & 30s `SW0` video |
| [`PROTOCOL.md`](PROTOCOL.md) | USB-UART `115200 8N1` line-delimited `@JSON` protocol specification |
| [`ENVIRONMENT.md`](ENVIRONMENT.md) | Pinned Python package versions (`requirements.txt`) & tool versions |
| [`BASELINE.md`](BASELINE.md) | Pre-upgrade `v1-verified` Step 0 benchmark & gate record |
| [`PS4_BitSerial_ZedRush_Final.pptx`](PS4_BitSerial_ZedRush_Final.pptx) | Final 7-slide presentation generated from `reports/summary.json` & `golden/results.json` |
| [`QA_CHEATSHEET.md`](QA_CHEATSHEET.md) | Technical Q&A defense sheet (DMA overhead, 26b overflow, power-of-two shifts) |
| **Plain-English Series (`00`–`10`):** | [`00_START_HERE.md`](00_START_HERE.md), [`01_GLOSSARY_FULL_FORMS.md`](01_GLOSSARY_FULL_FORMS.md), [`02_PROBLEM_STATEMENT_CHECKLIST.md`](02_PROBLEM_STATEMENT_CHECKLIST.md), [`03_ARCHITECTURE.md`](03_ARCHITECTURE.md), [`04_HOW_IT_WORKS_SIMPLE.md`](04_HOW_IT_WORKS_SIMPLE.md), [`05_PS_PL_PARTITION.md`](05_PS_PL_PARTITION.md), [`06_TEAM_PLAN.md`](06_TEAM_PLAN.md), [`07_VERIFICATION.md`](07_VERIFICATION.md), [`08_RESULTS_AND_BENCHMARKS.md`](08_RESULTS_AND_BENCHMARKS.md), [`09_JUDGE_QA.md`](09_JUDGE_QA.md), [`10_HARDWARE_BRINGUP.md`](10_HARDWARE_BRINGUP.md) |
| **Historical Archive:** | [`../archive/review1/README.md`](../archive/review1/README.md) (superseded Review 1 slides & notes) |
