# PS 4: MAC-Free Bit-Serial Neural Computation Engine

[![DSP48E1](https://img.shields.io/badge/DSP48E1-0%20%2F%20220-10b981?style=flat-square)](docs/guides/05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md)
[![Timing](https://img.shields.io/badge/100%20MHz-WNS%20%2B1.413%20ns-10b981?style=flat-square)](docs/guides/07_VIVADO_UTILIZATION_TIMING_POWER.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)
[![CI](https://github.com/priyanrajj-hub/idk-ai-did-it-bro-/actions/workflows/ci.yml/badge.svg)](https://github.com/priyanrajj-hub/idk-ai-did-it-bro-/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Live%20Demo-ps4--judge--rag.vercel.app-0ea5e9?style=flat-square)](https://ps4-judge-rag.vercel.app)

A multiplier-free bit-serial neural accelerator implementing a `561 -> 64 -> 6` **UCI HAR** 6-class human activity classifier on a **Digilent ZedBoard (`XC7Z020-CLG484-1`)** at `100 MHz` PL clock with **`0 / 220` `DSP48E1`** blocks. Activations stream least-significant-bit first (`x[b] ? (w << b) : 0`, subtracting the signed FC1 MSB plane) across `16` parallel LUT6 carry-chain PEs annotated with `(* use_dsp = "no" *)`, while physical slide switch `SW0` switches runtime execution between `8-bit` (`W8A8`) and `4-bit` (`W4A4`) modes without reset. Built by **Team *IDK AI DID IT BRO*** — **PRIYANRAJ J** (`CCE25020`) and **MAHADEVAN MS** (`CCE25004`) — for the **Zed Rush FPGA Hackathon** (Amrita Chennai). All headline figures derive directly from [`reports/benchmarks_n300.json`](reports/benchmarks_n300.json), [`reports/summary.json`](reports/summary.json), and [`golden/results.json`](golden/results.json).

**Quick Links:** [Documentation Index](docs/README.md) · [Judge Entry Hub](docs/guides/00_START_HERE_JUDGES.md) · [Final Report (PDF)](reports/PS4_ZedRush_Final_Report.pdf) · [Review 3 Deck](docs/PS4_ZedRush_Review3.pptx) · [`SW0` Live Video](docs/board_evidence/demo_sw0_live_toggle.mp4)

![PS 4 System Block Diagram](docs/block_diagram.png)

## Canonical Benchmarks & Compliance (`COM14`, `N=300` & Vivado `2026.1`)

| Metric | Result | Notes / Source | Status |
|---|---|---|---|
| **ARM Cortex-A9 `-O2` Latency (`N=300`)** | `232.6 us` (8b) / `232.8 us` (4b) | Scalar C baseline; [`reports/benchmarks_n300.json`](reports/benchmarks_n300.json) | PASS |
| **PL Alone `@100 MHz` (`N=300`)** | `191.0 us` (`19,106` cyc, 8b) / `98.7 us` (`9,874` cyc, 4b) | `1.21x` (8b) / `2.35x` (4b) vs ARM | PASS |
| **DMA + PL End-to-End (`N=300`)** | `196.7 us` (8b) / `104.3 us` (4b) | `1.18x` (8b) / `2.23x` (4b) vs ARM | PASS |
| **8-bit -> 4-bit PL Speedup** | `1.935x` end-to-end | `1.991x` compute+post only (`18,544`/`9,312` cyc); `2.000x` pure compute | PASS |
| **On-Board Golden Match (`N=300`)** | `300/300` bit-exact (`0` mismatches) | Subset acc.: `295/300` (`98.33%`) / `293/300` (`97.67%`) | PASS |
| **Full-Test Accuracy (`N=2,947`)** | Float32 `94.67%` · `W8A8` `94.88%` · `W4A4` `95.22%` | `0.34%` 4b-vs-8b gap within `±0.8%` noise; [`golden/results.json`](golden/results.json) | PASS |
| **FPGA Utilization (`XC7Z020`)** | `2,879` LUT (`5.41%`), `2,701` FF (`2.54%`), `24.5` BRAM36 (`17.5%`) | **`0 / 220` `DSP48E1`**, `0` latches; [`reports/summary.json`](reports/summary.json) | PASS |
| **Timing & Power (`100 MHz`)** | `WNS +1.413 ns`, `TNS 0.000 ns`, `WHS +0.030 ns`, `Fmax 116.46 MHz` | `1.757 W` est. (`0.071 W` PL dyn, low conf.) | PASS |
| **OOC 16-PE vs LUT-MAC** | `578` LUT / `0.007 W` vs `1,537` LUT / `0.021 W` | `2.66x` fewer LUTs, `3.0x` lower dyn power | PASS |
| **Verification & Synthesis Gates** | `0` DSP48 (Vivado & Yosys), 5/5 module TBs, `2,947 x 2` Verilator | `0` mismatches; SDF post-impl sim `0` X-states | PASS |
| **Rule 2 — PS/PL Partition** | Inputs via AXI-DMA; weights baked in BRAM init on `main` | DMA weight load on branch `v2-upgrade` (not merged) | PARTIAL |

*Disclosures: The `0.34%` gap where `W4A4` exceeds `W8A8` on `N=2,947` lies within `±0.8%` binomial sampling noise; we do not claim 4-bit is more accurate than 8-bit. Power figures are Vivado vectorless estimates (no board power rail measurement). The browser phone IMU mode is a software-side demo only (`91.67%` 8b / `83.33%` 4b on `N=12` windows, [`reports/imu_validation.json`](reports/imu_validation.json)).*

## Hardware Architecture & Live Board Controls

The programmable logic (`ps4_bitserial_top.v`) contains 5 mandatory synchronous modules operating in a single `100 MHz` `FCLK_CLK0` domain (`562` RX handshake + `18,464`/`9,232` compute + `80` post/prefetch cycles):

| Module | File | Role |
|---|---|---|
| M1 — Input Serializer & BRAM | [`rtl/bit_serial_serializer_bram.v`](rtl/bit_serial_serializer_bram.v) | Stores `561` `int8` inputs, streams LSB-first bit planes |
| M2 — 16-PE Bit-Serial Array | [`rtl/bit_serial_pe_array.v`](rtl/bit_serial_pe_array.v) | `16` parallel LUT6 carry-chain PEs, `26-bit` signed accumulators |
| M3 — Precision Control FSM | [`rtl/precision_ctrl_fsm.v`](rtl/precision_ctrl_fsm.v) | 2-FF synchronized `SW0` runtime `8-bit`/`4-bit` latch |
| M4 — Post-Proc & ArgMax | [`rtl/post_proc_argmax.v`](rtl/post_proc_argmax.v) | Bias add, ReLU, power-of-two shift requantization, 6-class ArgMax |
| M5 — AXI4-Lite Demo Interface | [`rtl/axi_demo_if.v`](rtl/axi_demo_if.v) | Status/cycle/accuracy registers (`0x4000_0000`) & LED outputs |

- **On-board controls:** `SW0=1` selects `8-bit` (`W8A8`, `19,106` cyc); `SW0=0` selects `4-bit` (`W4A4`, `9,874` cyc); `SW[7:1]` selects test sample index; `BTNC`/`BTND`/`BTNL`/`BTNR`/`BTNU` trigger burst, compare, step, and 300-sweep runs; `LD[2:0]` shows predicted class, `LD3` mode, `LD4` match, `LD5` busy, `LD6` done toggle, and `LD7` zero-DSP48 flag.
- **Web interfaces:** [`app/`](app/) runs the local Verilator RTL studio; [`judge_rag/`](judge_rag/) hosts the deployed Vercel WebSerial dashboard and citation-grounded Q&A assistant.

## Repository Layout

```text
.
├── .github/          # CI workflow, PR & issue templates
├── rtl/              # 5 mandatory PL modules, ps4_bitserial_top.v, mac_baseline_ref.v
├── tb/               # Self-checking module TBs, system TB, post-impl SDF TB, Verilator harness
├── vivado/           # Batch Tcl scripts, Yosys DSP=0 gate & Digilent ZedBoard XDC
├── sw/               # Bare-metal ARM Cortex-A9 -O2 firmware, benchmarks & deploy scripts
├── golden/           # UCI HAR dataset loader, PyTorch QAT model & bit-exact Python reference
├── release/          # Prebuilt BOOT.BIN, .bit, .xsa, .elf & SHA256SUMS.txt
├── reports/          # Machine-readable JSON/RPT outputs, FINAL_REPORT.md & PDF report
├── proofs/           # Standalone per-rule proof documents (01..10) & CSV/JSON data
├── docs/             # docs/README.md, guides/ (00..13 + START_HERE), diagrams, evidence & PPTX
├── app/              # Local Verilator RTL studio server
├── judge_rag/        # Deployed Vercel WebSerial dashboard & citation-grounded Q&A RAG
├── tools/            # HIL test runner, site/report generators & link checker
├── tests/            # Number consistency gate & RAG evaluation suite
└── archive/          # Superseded Review 1 history (excluded from active metrics & RAG index)
```

## Quick Start

```bash
# 1. Install Python dependencies and run local verification (no Vivado/board required)
pip install -r requirements.txt
python tests/test_number_consistency.py
python tools/check_links.py
pytest -v tests golden/test_golden.py app/test_end_to_end.py
node judge_rag/test_vercel_local.mjs

# 2. Optional: run golden, RTL simulation, Yosys check & report generation
make check-local

# 3. Optional: Vivado 2026.1 / Vitis 2026.1 hardware rebuild & physical ZedBoard HIL
make impl
make fw
python tools/hil_test.py --samples 300

# 4. Launch local Verilator RTL studio (deployed WebSerial UI: ps4-judge-rag.vercel.app)
python app/server.py --port 8080
```

*Board bring-up, boot jumpers (`JP7..JP11`), `J14`/`J17` wiring, and `COM14` troubleshooting are documented in [`docs/HARDWARE_BRINGUP.md`](docs/HARDWARE_BRINGUP.md).*

## Verification Summary

| Gate | Tool / Scope | Result | Status |
|---|---|---|---|
| **Unit Testbenches** | Icarus Verilog (`mod1`..`mod5`) | `5 / 5` self-checking TBs ([`reports/sim_results.json`](reports/sim_results.json)) | PASS |
| **System RTL Simulation** | Icarus (`N=20`), Vivado `xsim` (`N=20`) | `19,106` (8b) / `9,874` (4b) cyc, `1.935x` speedup | PASS |
| **Full-Dataset RTL Parity** | Verilator (`2,947 x 2 = 5,894` inferences) | `0` mismatches vs Python golden (`W8A8` `94.88%`, `W4A4` `95.22%`) | PASS |
| **Independent Synthesis** | Yosys `0.71+140` (`synth_xilinx`) | `0` `DSP48E1`, `0` latches ([`reports/yosys_synth_summary.json`](reports/yosys_synth_summary.json)) | PASS |
| **Post-Impl Timing Sim** | Vivado `2026.1` SDF (`100 MHz`) | `29,030` checks, `0` X-states ([`reports/sim/post_impl_timing_sim.log`](reports/sim/post_impl_timing_sim.log)) | PASS |
| **Physical Hardware (`COM14`)** | Digilent ZedBoard (`BOOT.BIN`, `N=300`) | `300/300` bit-exact (`0` mismatches), `0` `DSP48E1` | PASS |

## Documentation & Proofs

- **Full Documentation Index:** [`docs/README.md`](docs/README.md)
- **Judge Guides (`00`–`13` + `START_HERE.md`):** [`docs/guides/00_START_HERE_JUDGES.md`](docs/guides/00_START_HERE_JUDGES.md) · [`docs/guides/START_HERE.md`](docs/guides/START_HERE.md)
- **Architecture & Proofs:** [`docs/guides/02_ARCHITECTURE_AND_5_MODULES.md`](docs/guides/02_ARCHITECTURE_AND_5_MODULES.md) · [`proofs/README.md`](proofs/README.md)
- **Benchmarks & Fairness Audit:** [`docs/guides/08_BENCHMARKS_AND_MAC_COMPARISON.md`](docs/guides/08_BENCHMARKS_AND_MAC_COMPARISON.md) · [`docs/ARM_BASELINE_AUDIT.md`](docs/ARM_BASELINE_AUDIT.md)
- **Hardware Evidence & Demo Script:** [`docs/board_evidence/README.md`](docs/board_evidence/README.md) · [`docs/JUDGE_DEMO_SCRIPT.md`](docs/JUDGE_DEMO_SCRIPT.md)
- **Prebuilt Binaries & Checksums:** [`release/README.md`](release/README.md) · [`docs/guides/13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`](docs/guides/13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md)

## Community & Project Info

- **Team:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`) — Team *IDK AI DID IT BRO*
- **Contributing:** [`CONTRIBUTING.md`](CONTRIBUTING.md)
- **Security Policy:** [`SECURITY.md`](SECURITY.md)
- **Code of Conduct:** [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md)
- **Changelog:** [`CHANGELOG.md`](CHANGELOG.md)
- **Citation:** [`CITATION.cff`](CITATION.cff)
- **License:** [MIT](LICENSE)
