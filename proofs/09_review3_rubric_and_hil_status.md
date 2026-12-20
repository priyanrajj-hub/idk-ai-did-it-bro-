# Proof 09 — Review 3 Final Demo Readiness & On-Board HIL Status (60 Marks)

- **Artifact Presence on Current Checkout:**
  - `reports/ps4_system_wrapper.bit`: **`BUILT`**
  - `reports/ps4_system_wrapper.xsa`: **`BUILT`**
  - `sw/build/ps4_demo_app.elf`: **`BUILT`**
  - `sw/build/BOOT.BIN`: **`BUILT`**
  - `docs/PS4_ZedRush_Review3.pptx`: **`BUILT`**
- **Physical Board Status (`reports/benchmarks_n300.json` headline; historical 50-sample `reports/hil.json`):** **DONE** — follow `docs/HARDWARE_BRINGUP.md` then run `python3 tools/hil_test.py --port COM14 --samples 50 --sw0-check`.
  - Verified `300/300` bit-exact (`0` mismatches) on `COM14` | `SW0` evidence: `evidence: docs/board_evidence/demo_sw0_live_toggle.mp4, docs/board_evidence/08_uart_sw0_4b_vs_8b_toggle.png (manual SW0 flip verified; automated --sw0-check flag pending)`.
- **SD Card Interactive Demo Image:** Flash `release/BOOT.BIN` (`ps4_demo_app`) for live `SW[7:0]` + Chrome WebSerial; `all_benchmarks_suite/BOOT.bin` prints the automated `N=300` comparison table once at boot.
