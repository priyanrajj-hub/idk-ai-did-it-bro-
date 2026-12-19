# Superseded Review 1 Materials (`archive/review1/`)

These files were prepared at **12:30 PM on 19 Dec 2026** for Review 1 (15 marks) before Phase A/B/C audit and final implementation upgrades.

- **`REVIEW_1_PPT/`** and **`review1_docs/`** are **superseded** by:
  - Current 7-slide presentation: [`docs/PS4_BitSerial_ZedRush_Final.pptx`](../../docs/PS4_BitSerial_ZedRush_Final.pptx)
  - Authoritative hardware reports: [`reports/summary.json`](../../reports/summary.json) (`WNS = +1.413 ns`, `Fmax = 116.46 MHz`, `0 / 220 DSP48E1`)
  - Unified end-to-end cycle counts (first accepted AXI4-Stream beat to `done_pulse`): **`19,106` cycles (8-bit)** vs **`9,874` cycles (4-bit)** (`1.935x`) — whereas Review 1 decks quoted `18,544` / `9,312` (**compute + post-processing only**, excluding the `562`-cycle RX stream) and early `WNS = +0.439 ns`.
  - Complete proof index: [`START_HERE.md`](../../START_HERE.md), [`docs/EVIDENCE_MAP.md`](../../docs/EVIDENCE_MAP.md), and [`reports/FINAL_REPORT.md`](../../reports/FINAL_REPORT.md).
