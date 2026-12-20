# PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Zed Rush FPGA Hackathon (Amrita Chennai)** · **Team *IDK AI DID IT BRO*:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`)  
**Judge Entry Point:** [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md) · **Full Report:** [`reports/PS4_ZedRush_Final_Report.pdf`](reports/PS4_ZedRush_Final_Report.pdf) · **Deck:** [`docs/PS4_ZedRush_Review3.pptx`](docs/PS4_ZedRush_Review3.pptx) · **SW0 Video:** [`demo_sw0_live_toggle.mp4`](docs/board_evidence/demo_sw0_live_toggle.mp4) · **Live Workbench:** https://ps4-judge-rag.vercel.app

We implement a multiplier-free bit-serial neural network (`561 -> 64 -> 6` **UCI HAR** 6-class activity classifier) on a **Digilent ZedBoard (`XC7Z020-CLG484-1`)** at `100 MHz` PL clock with **`0 / 220` `DSP48E1`** blocks. Instead of hardware multipliers, each activation is streamed least-significant-bit first (`x[b] ? (w << b) : 0`, subtracting the signed FC1 MSB plane) across `16` parallel LUT6 carry-chain PEs with `(* use_dsp = "no" *)`, while physical slide switch `SW0` selects `8-bit` (`W8A8`) vs `4-bit` (`W4A4`) execution at runtime without reset. All numbers below come strictly from [`reports/`](reports/), [`golden/results.json`](golden/results.json), and the canonical `N=300` on-board benchmark run (`COM14`). *Web interfaces: `app/` runs the local Verilator RTL studio; `judge_rag/` runs the deployed Vercel WebSerial + Q&A dashboard.*

## Live ZedBoard Verification (COM14, N=300)

| Metric | Just PS Alone (ARM `-O2`) | Just PL Alone (`100 MHz` FPGA) | Whole System (`PS + AXI-DMA + PL`) | Status |
|---|---|---|---|---|
| **8-bit (`W8A8`, `SW0=1`) Latency** | `232.6 us` | `191.0 us` (`19,106` cyc) | `196.7 us` (`DMA+PL E2E`) | PASS |
| **4-bit (`W4A4`, `SW0=0`) Latency** | `232.8 us` | `98.7 us` (`9,874` cyc) | `104.3 us` (`DMA+PL E2E`) | PASS |
| **Speedup vs ARM PS (`8b` / `4b`)** | `1.00x` / `1.00x` | `1.21x` / `2.35x` | `1.18x` / `2.23x` | PASS |
| **8b -> 4b PL Speedup & On-Board Golden Match** | `1.00x` (`32b` ARM) | `1.935x` E2E (`2.000x` pure compute; `1.991x` compute+post only at `18,544`/`9,312`) · **`300/300` match** | `300/300` bit-exact (`0` mismatches, `0` DSP48) | PASS |
| **Golden-reference accuracy on the first 300 vectors (subset)** | `295/300` (`98.33%`) / `293/300` (`97.67%`) | `295/300` / `293/300` | `295/300` / `293/300` | PASS |

![Live COM14 N=300 All-In-One Benchmark Table](docs/board_evidence/18_zedboard_all_benchmarks_suite_clean_table_com14.png)

## Hardware Fit, Full-Dataset Accuracy & Compliance

| Criterion | Verified Result (`reports/summary.json`, `golden/results.json`, `reports/benchmarks_n300.json`) | Status |
|---|---|---|
| **Full-Test-Set Accuracy (`N=2,947`)** | Float32 `94.67%` (`2,790/2,947`) · `W8A8` `94.88%` (`2,796/2,947`) · `W4A4` `95.22%` (`2,806/2,947`) | PASS |
| **Utilization (`XC7Z020`)** | `2,879` LUT (`5.41%`), `2,701` FF (`2.54%`), `24.5` BRAM36 (`17.5%`), **`0 / 220` DSP48**, `0` latches | PASS |
| **Timing & Power (`100 MHz`)** | `WNS +1.413 ns`, `TNS 0.000 ns`, `WHS +0.030 ns`, `Fmax 116.46 MHz`; `1.757 W` est. (`0.071 W` PL dyn, low conf.) | PASS |
| **16-PE OOC vs LUT-MAC** | `578` LUT / `0.007 W` (Bit-Serial) vs `1,537` LUT / `0.021 W` (LUT-MAC) -> `2.66x` LUT & `3.0x` dyn power | PASS |
| **Rule 1, 3, 4, 5, 6 Gates** | `0` DSP48 in Vivado & Yosys; 5/5 module TBs + `2,947x2` Verilator (`0` mismatch) + SDF (`0` X-states); no ext. sensors | PASS |
| **Rule 2 — PS/PL Partition** | **PARTIAL (inputs via AXI-DMA; weights in BRAM init; DMA weight load on branch `v2-upgrade`, not merged)** | PARTIAL |

*(Note: On `N=2,947`, the `0.34%` gap where `W4A4` exceeds `W8A8` is within `±0.8%` binomial sampling noise and we do not claim 4-bit is more accurate than 8-bit. Power is Vivado vectorless estimation and no ARM board power was measured; earlier `50-sample` `reports/hil.json` is retained only as history.)*

## Repository Layout

- **Judge Top-Level Guides (Single Entry Set):** [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md) .. [`13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`](13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md)
- **`docs/`:** [`HARDWARE_BRINGUP.md`](docs/HARDWARE_BRINGUP.md), [`JUDGE_DEMO_SCRIPT.md`](docs/JUDGE_DEMO_SCRIPT.md), [`QA_CHEATSHEET.md`](docs/QA_CHEATSHEET.md), [`ARM_BASELINE_AUDIT.md`](docs/ARM_BASELINE_AUDIT.md), [`PS4_ZedRush_Review3.pptx`](docs/PS4_ZedRush_Review3.pptx), [`board_evidence/`](docs/board_evidence/), [`screenshots/`](docs/screenshots/), [`waveforms/`](docs/waveforms/)
- **Hardware & Firmware:** [`rtl/`](rtl/) (5 PL modules + `ps4_bitserial_top.v`), [`tb/`](tb/), [`vivado/`](vivado/), [`sw/`](sw/), [`release/`](release/README.md) (`BOOT.BIN`, `.bit`, `.xsa`, `.elf`, `SHA256SUMS.txt`)
- **Golden Model, Verification & Web:** [`golden/`](golden/README.md), [`reports/`](reports/FINAL_REPORT.md), [`proofs/`](proofs/README.md), [`tools/`](tools/), [`tests/`](tests/), [`app/`](app/), [`judge_rag/`](judge_rag/)

## Quick Verification Commands

```bash
pip install -r requirements.txt && make all
python tests/test_number_consistency.py
python tools/check_links.py
pytest -q tests golden/test_golden.py
python tb/run_sims.py --tool all --samples 20
```

> License: [MIT](LICENSE) · Full Guide Index: [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md)
