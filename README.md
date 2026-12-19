<div align="center">

# PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Zero-DSP48E1 Bit-Serial DNN Accelerator on Digilent ZedBoard (`Zynq-7000 XC7Z020-CLG484-1`) @ `100 MHz` PL**

**Team *"IDK AI DID IT BRO"*** — **PRIYANRAJ J** (`CCE25020`) · **MAHADEVAN MS** (`CCE25004`)
Zed Rush Hackathon · DREAM, Amrita Chennai (`2026-12-19` – `2026-12-20`)

[**Live Dashboard & Judge Q&A (Vercel)**](https://ps4-judge-rag.vercel.app) · [**17-Page IEEE Report (PDF)**](PS4_ZedRush_Final_Report.pdf) · [**7-Slide Final Deck (PPTX)**](docs/PS4_BitSerial_ZedRush_Final.pptx) · [**Live `SW0` Toggle Video (MP4)**](docs/board_evidence/demo_sw0_live_toggle.mp4)

[**Start Here for Judges (`00_START_HERE_JUDGES.md`)**](00_START_HERE_JUDGES.md) · [**Proof Pack (`proofs/`)**](proofs/README.md) · [**Board Release Binaries (`release/`)**](release/README.md)

</div>

---

## Executive Scorecard (Measured & Bit-Exact)

Every number below comes directly from generated synthesis/simulation artifacts in [`reports/summary.json`](reports/summary.json), [`golden/results.json`](golden/results.json), [`reports/sim_results.json`](reports/sim_results.json), [`reports/yosys_synth_summary.json`](reports/yosys_synth_summary.json), and [`reports/imu_validation.json`](reports/imu_validation.json).

| Criterion | Verified Result | Source / Proof File | Status |
|---|---|---|---|
| **Hard Rule 1 — Zero DSP48 / No `*`** | **`0 / 220` DSP48E1 (`0.0%`)** in Vivado + Yosys `0.71+140`; no `*` on data paths | [`05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md`](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md) | **PASS** |
| **Hard Rule 2 — 5 PL Modules + PS Role** | All **5** core modules in PL; ARM handles DMA, AXI4-Lite, UART UI & `-O2` C baseline | [`02_ARCHITECTURE_AND_5_MODULES.md`](02_ARCHITECTURE_AND_5_MODULES.md) | **PASS** |
| **Hard Rule 3 — Full Verification Parity** | **5/5** module TBs + **`2,947 x 2`** Verilator RTL (`0` mismatches) + SDF (`0` X-states) | [`06_VERIFICATION_AND_WAVEFORMS.md`](06_VERIFICATION_AND_WAVEFORMS.md) | **PASS** |
| **Hard Rule 4 — 100 MHz Timing & Latches** | **`WNS = +1.413 ns`**, **`TNS = 0.0 ns`**, **`WHS = +0.03 ns`**, **`Fmax = 116.46 MHz`**, **`0` latches** | [`07_VIVADO_UTILIZATION_TIMING_POWER.md`](07_VIVADO_UTILIZATION_TIMING_POWER.md) | **PASS** |
| **SoC Resource Utilization (`XC7Z020`)** | **`2,879` LUTs (`5.41%`)**, **`2,701` FFs (`2.54%`)**, **`24.5` BRAM36 (`17.5%`)**, **`0` DSP48** | [`reports/summary.json`](reports/summary.json) | **PASS** |
| **UCI HAR Accuracy (`561 -> 64 -> 6`)** | Float32 **`94.67%`** · `W8A8` **`94.88%`** (`2,796/2,947`) · `W4A4` **`95.22%`** (`2,806/2,947`) | [`04_GOLDEN_MODEL_AND_ACCURACY.md`](04_GOLDEN_MODEL_AND_ACCURACY.md) | **PASS** |
| **Dynamic `SW0` Precision Scaling** | `8-bit` (`SW0=1`) **`19,106` cyc (`191.06 us`)** vs `4-bit` (`SW0=0`) **`9,874` cyc (`98.74 us`)** -> **`1.935x`** end-to-end (`18,544` vs `9,312` compute+post = `1.991x`) | [`09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md`](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | **PASS** |
| **16-PE OOC Area & Power vs LUT-MAC** | **`578` LUTs / `0.007 W`** (Ours) vs **`1,537` LUTs / `0.021 W`** (Parallel LUT-MAC) -> **`2.66x` smaller, `3.0x` lower power** | [`08_BENCHMARKS_AND_MAC_COMPARISON.md`](08_BENCHMARKS_AND_MAC_COMPARISON.md) | **PASS** |
| **SoC Power (`reports/power.rpt`)** | **`1.757 W`** total (`1.539 W` PS7 + **`0.071 W` PL dynamic** + `0.147 W` static, vectorless) | [`proofs/05_rule_benchmarks_and_power.md`](proofs/05_rule_benchmarks_and_power.md) | **PASS** |
| **WebSerial & Live ZedBoard Hardware** | Live `COM14` JSON stream + hardware `SW0` toggle + all 6 HAR classes captured on ZedBoard | [`09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md`](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | **LIVE** |

---

## Visual Proof Gallery

### 1. Architecture & Vivado 2026.1 IP Integrator Block Design

| 5-Module Bit-Serial PL Architecture & PS Boundary | Vivado `ps4_system` Block Design (`Zynq PS` + `AXI-DMA` + `ps4_core_0`) |
| :---: | :---: |
| ![5-Module Bit-Serial PL Architecture Block Diagram](docs/block_diagram.png) | ![Vivado Block Design ps4_system](docs/screenshots/15_vivado_block_design_ps4_system.png) |
| *Modules 1–5 in PL (`P=16` PEs, `26`-bit signed accumulators, `SW0` precision select) with AXI-DMA MM2S + AXI4-Lite PS orchestration.* | *Full SoC block design integrating `ps7_0` (`FCLK_CLK0 = 100 MHz`), `axi_dma_0`, `axi_gpio_0`, SmartConnect, and custom `ps4_core_0`.* |

### 2. Hardware Hard-Gate Proofs (`0 DSP48E1`, `+1.413 ns` WNS, Power Breakdown)

| Combined Proof: `0 / 220` DSP48E1 + `WNS = +1.413 ns` @ `100 MHz` | Routed `XC7Z020` Floorplan & Setup / Hold Timing Summary |
| :---: | :---: |
| ![Vivado Combined DSP 0 and Timing Closure Proof](docs/screenshots/18_vivado_dsp0_and_timing_combined.png) | ![Vivado Implemented Floorplan and Timing +1.413 ns](docs/screenshots/16_vivado_impl_device_timing_1413ns.png) |
| *Single Vivado GUI view showing `DSPs: 0 / 220 (0.00%)` alongside implemented setup `WNS = +1.413 ns` (`TNS = 0.000 ns`, `8,645` endpoints).* | *Routed `XC7Z020-CLG484-1` device layout (`5.41%` LUTs, `2.54%` FFs) with positive setup and hold (`WHS = +0.030 ns`) margins.* |

| Synthesis Utilization Report (`DSPs: 0 / 220`) | Hierarchical Power Report (`1.757 W` Total, `0.071 W` PL Dynamic) |
| :---: | :---: |
| ![Vivado Synthesis Utilization 0 DSP48E1](docs/screenshots/17_vivado_synth_dsp0_reports.png) | ![Vivado Power Summary 1.757 W](docs/screenshots/19_vivado_power_summary_1757w.png) |
| *Synthesized netlist report proving zero hardware DSP48 multipliers are inferred anywhere in `ps4_system_wrapper`.* | *Implemented power analysis: `1.539 W` ARM PS7 + `0.071 W` PL dynamic (`0.043 W` BRAM, `0.011 W` Clocks, `0.008 W` Logic, `0.008 W` Signals, `0.003 W` I/O).* |

### 3. Quantitative Benchmarks & Cycle-Accurate Waveforms

| Golden & RTL Accuracy (`N = 2,947` UCI HAR) | 4-bit vs 8-bit Cycles & `16-PE` LUT Area Comparison |
| :---: | :---: |
| ![UCI HAR Accuracy Float32 W8A8 W4A4](docs/charts/bench_accuracy.png) | ![4-bit vs 8-bit Cycles and LUT Area Comparison](docs/charts/bench_cycles_and_area.png) |
| *Power-of-two QAT preserves full accuracy without multipliers: Float32 `94.67%`, `W8A8` `94.88%`, `W4A4` `95.22%` (`0` RTL mismatches).* | *Dynamic `SW0` halves bit-plane passes (`19,106` -> `9,874` cyc, `1.935x` e2e), while `P=16` bit-serial uses `2.66x` fewer LUTs than LUT-MAC.* |

| Vivado `xsim` Behavioral Waveform Overview | Live `8-bit` (`19,106` cyc) -> `4-bit` (`9,874` cyc) Mode Transition |
| :---: | :---: |
| ![Vivado xsim Waveform Overview](docs/waveforms/vivado_xsim_overview.png) | ![Vivado xsim Dynamic Mode Transition Zoom](docs/waveforms/vivado_xsim_zoom_transition.png) |
| *End-to-end AXIS vector intake, bit-plane compute (`P=16` PEs), post-processing, ArgMax, and AXI4-Lite completion signals.* | *Zoomed `xsim` capture showing `SW0` latched at inference start and clean cycle-count transition between `8b` and `4b` modes.* |

<details>
<summary><strong>More Waveform Captures (`GTKWave` / `xsim` Zoom Views)</strong></summary>

| `4-bit` vs `8-bit` Cycle Comparison Plot | Bit-Plane & Accumulator Zoom Detail |
| :---: | :---: |
| ![4-bit vs 8-bit Waveform Plot](docs/waveforms/waveform_4b_vs_8b.png) | ![Waveform Zoom Detail](docs/waveforms/waveform_zoom_detail.png) |

| `xsim` Zoomed 2x Mode Transition (`Vivado GUI`) | `xsim` Behavioral Simulation Log Pass (`Wrapper`) |
| :---: | :---: |
| ![Vivado xsim Zoomed 2x Transition](docs/screenshots/14_vivado_xsim_zoomed_2x_transition.png) | ![Vivado Behavioral Simulation Pass](docs/screenshots/03_vivado_behav_sim_wrapper_bitstream_ok.png) |

</details>

### 4. Physical Digilent ZedBoard, Hardware Manager & Live `COM14` Proofs

| Powered ZedBoard Running PS4 (`DONE` + `LD[7:0]` Active) | Close-Up: `POWER`, Blue `DONE`, `LD7` (`0 DSP`) & Status LEDs |
| :---: | :---: |
| ![Powered ZedBoard with DONE and LD7..LD0 Lit](docs/board_evidence/05_zedboard_powered_done_leds_lit.jpg) | ![ZedBoard Close-Up LEDs DONE and Power](docs/board_evidence/11_zedboard_closeup_leds_done_power.jpg) |
| *Real `XC7Z020` ZedBoard on the bench running bare-metal firmware + `100 MHz` PL accelerator over single-cable USB-UART / JTAG.* | *Hardware indicator LEDs confirm `POWER` OK, FPGA configured (`DONE`), `LD7=1` (`0 DSP48` safety flag), mode bit `M8`, and predicted class ID.* |

| Vivado Hardware Manager (`xc7z020_1` Programmed) | UART Console: `50`-Vector Burst & `300`-Vector Sweep `PASS` |
| :---: | :---: |
| ![Vivado Hardware Manager Programmed](docs/screenshots/20_vivado_hw_manager_programmed.png) | ![UART HIL 50-Vector Burst and 300-Vector Sweep Pass](docs/board_evidence/06_hil_50vectors_300sweep_pass.png) |
| *Vivado 2026.1 Hardware Manager connected over `xilinx_tcf/Digilent/210248B77DE3` confirming `xc7z020_1` programmed with our `.bit`.* | *Bare-metal UART JSON telemetry verifying hardware predictions against golden labels across burst and sweep runs.* |

| Live Hardware `SW0` Flip (`19,106` <-> `9,874` Cycles) | Vercel Dashboard Connected Live to ZedBoard (`COM14`) |
| :---: | :---: |
| ![UART SW0 4b vs 8b Live Switch Toggle](docs/board_evidence/08_uart_sw0_4b_vs_8b_toggle.png) | ![Vercel WebSerial Live Connected COM14](docs/board_evidence/10_webserial_live_connected_com14.jpg) |
| *Flipping physical switch `SW0` changes the latched hardware execution mode between `8b` (`19,106` cycles) and `4b` (`9,874` cycles) with no reset.* | *[`ps4-judge-rag.vercel.app`](https://ps4-judge-rag.vercel.app) bound directly to `Cypress-USB2UART-Ver1.0G (COM14)` displaying live registers, LEDs, switches, and logits.* |

### 5. All 6 UCI HAR Activity Classes Captured Live on ZedBoard

| `Standing` (`4b`, `9,874` cyc) | `Walking Downstairs` (`4b`, `9,874` cyc) | `Laying` (`4b`, `9,874` cyc) |
| :---: | :---: | :---: |
| ![Standing 4b Live Capture](docs/board_evidence/capture_01_standing_4b_9874cyc.png) | ![Walking Downstairs 4b Live Capture](docs/board_evidence/capture_02_walking_downstairs_4b_9874cyc.png) | ![Laying 4b Live Capture](docs/board_evidence/capture_03_laying_4b_9874cyc.png) |

| `Walking Upstairs` (`8b`, `19,106` cyc) | `Sitting` (`8b`, `19,106` cyc) | `Walking` (`4b`, `9,874` cyc) |
| :---: | :---: | :---: |
| ![Walking Upstairs 8b Live Capture](docs/board_evidence/capture_04_walking_upstairs_8b_19106cyc.png) | ![Sitting 8b Live Capture](docs/board_evidence/capture_05_sitting_8b_19106cyc.png) | ![Walking 4b Live Capture](docs/board_evidence/capture_06_walking_4b_9874cyc.png) |

<details>
<summary><strong>More Board Setup Photos & WebSerial / UART Captures (`01`–`04`, `07`, `09`)</strong></summary>

| Switches, Buttons & `VADJ` Jumper | `MIO` SD / JTAG Boot Jumpers (`J17`) |
| :---: | :---: |
| ![ZedBoard Switches and VADJ](docs/board_evidence/02_zedboard_switches_buttons_vadj.jpg) | ![ZedBoard MIO Jumpers and J17 PROG](docs/board_evidence/03_zedboard_mio_jumpers_j17_prog.jpg) |

| Bench Wiring (`ZedBoard` + Laptop USB) | Live GPIO / Switch JSON Telemetry | WebSerial `COM14` Port Picker |
| :---: | :---: | :---: |
| ![ZedBoard Bench Wiring](docs/board_evidence/04_zedboard_laptop_bench_wiring.jpg) | ![UART GPIO Switch JSON Stream](docs/board_evidence/07_uart_gpio_sw_json_stream.png) | ![WebSerial COM14 Port Picker](docs/board_evidence/09_webserial_port_picker_com14.png) |

</details>

---

## Judge Fast-Track Repository Guide (`00`–`13`)

Every hackathon rubric item, architectural detail, and verification proof is separated into clear numbered files at the root so judges can jump directly to what they want to inspect:

| File | What Judges Verify Inside |
|---|---|
| [`00_START_HERE_JUDGES.md`](00_START_HERE_JUDGES.md) | 60-second executive summary, rubric tick table, and key numbers |
| [`01_PROBLEM_STATEMENT_COMPLIANCE.md`](01_PROBLEM_STATEMENT_COMPLIANCE.md) | Line-by-line mapping to every PDF rule, Review 1/2/3 rubric, and PS 4 expected outcome |
| [`02_ARCHITECTURE_AND_5_MODULES.md`](02_ARCHITECTURE_AND_5_MODULES.md) | Block diagram, `P=16` bit-serial array, `26`-bit accumulators, AXI4-Stream / AXI4-Lite map, and all 5 PL RTL modules |
| [`03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md`](03_INPUTS_DATA_FORMATS_AND_WORKFLOW.md) | Exact input format (`561` signed `int8`), power-of-two shift quantization, DMA frame packing, and UART JSON protocol |
| [`04_GOLDEN_MODEL_AND_ACCURACY.md`](04_GOLDEN_MODEL_AND_ACCURACY.md) | Power-of-two QAT training, pure-integer bit-serial Python reference, and `26`-bit signed overflow proof |
| [`05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md`](05_ZERO_DSP48_AND_NO_MULTIPLIER_PROOF.md) | `0 / 220` DSP48E1 proof across Vivado & Yosys, `(* use_dsp = "no" *)`, and RTL operator audit |
| [`06_VERIFICATION_AND_WAVEFORMS.md`](06_VERIFICATION_AND_WAVEFORMS.md) | 5 module unit TBs, AXI backpressure tests, `2,947 x 2` Verilator parity, post-impl SDF sim, and waveform analysis |
| [`07_VIVADO_UTILIZATION_TIMING_POWER.md`](07_VIVADO_UTILIZATION_TIMING_POWER.md) | Full SoC LUT/FF/BRAM/DSP utilization, `WNS +1.413 ns` (`116.46 MHz` Fmax), `0` latches, and hierarchical power |
| [`08_BENCHMARKS_AND_MAC_COMPARISON.md`](08_BENCHMARKS_AND_MAC_COMPARISON.md) | OOC 16-PE comparison against LUT-MAC & DSP-MAC, plus cycle/latency breakdown |
| [`09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md`](09_ON_BOARD_ZEDBOARD_RESULTS_AND_SWITCH_GUIDE.md) | ZedBoard hardware brings-up, `SW0`/`SW7..1`/button functions, LED map, live `COM14` captures, and uncalibrated timer note |
| [`10_LIMITATIONS_AND_HONEST_TRADEOFFS.md`](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md) | Honest disclosure: `1.935x` e2e cycle ratio (`562`-cyc RX), vectorless power, `83.33%` (`10/12`) software-only phone IMU path, timer calibration |
| [`11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md`](11_JUDGE_QA_AND_FULL_FORMS_GLOSSARY.md) | Concise Q&A answers and full forms of every hardware/ML acronym |
| [`12_PS_PL_PARTITION_AND_TEAM_PLAN.md`](12_PS_PL_PARTITION_AND_TEAM_PLAN.md) | Strict ARM PS vs PL boundary and 2-member execution split |
| [`13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`](13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md) | One-command Make targets, Python/Vivado reproduction steps, and `release/` bitstream/firmware hashes |

---

## Repository Layout & Companion Apps

```text
ps4-bitserial/
├── rtl/                  # 5 mandatory PL modules + ps4_bitserial_top.v + OOC MAC reference core
├── tb/                   # Self-checking module testbenches + full 2,947-vector Verilator & xsim suites + vectors/
├── golden/               # UCI HAR loader, power-of-two QAT training, bit-exact integer reference, pytest checks
├── vivado/               # Non-GUI Tcl scripts (project, block design, synth/impl gates, OOC sweep, Digilent XDC)
├── sw/                   # Bare-metal ARM C firmware (DMA, AXI4-Lite driver, -O2 C baseline, UART JSON protocol)
├── release/              # Ready-to-run ZedBoard binaries (BOOT.BIN, ps4_system_wrapper.bit/.xsa, ps4_demo_app.elf)
├── proofs/               # Dedicated per-rule & per-rubric markdown proofs + CSV/JSON machine evidence
├── reports/              # Real Vivado utilization, timing, power, DRC, Yosys summary, sim logs & IMU validation
├── docs/                 # Diagrams, charts, waveforms, Vivado GUI screenshots, ZedBoard photos, 7-slide PPTX
├── judge_rag/            # Deployed Vercel app (https://ps4-judge-rag.vercel.app) — WebSerial, /api/infer, Judge RAG
├── app/                  # Local interactive Next.js + Verilator workbench for running local RTL simulations
├── tools/                # gen_site_data.py, gen_final_report.py, hil_test.py, deploy_zedboard.py
└── tests/                # Automated number-consistency, API parity, WebSerial/IMU, and 30-question RAG eval suites
```

- **`app/` vs `judge_rag/`:** [`judge_rag/`](judge_rag/) is the **deployed Vercel application** (`https://ps4-judge-rag.vercel.app`) serving the live WebSerial ZedBoard hardware workbench, the cloud `/api/infer` bit-serial API, and the grounded Judge Q&A RAG engine backed by [`public/data/metrics.json`](judge_rag/public/data/metrics.json). [`app/`](app/) is a companion **local Verilator developer studio** for stepping local RTL simulations without touching the live site.

---

## Reproduce in One Command

```bash
pip install -r requirements.txt
make golden        # UCI HAR dataset + W8A8/W4A4 QAT + integer reference + 26b overflow proof + vectors
make sim           # 5/5 module unit TBs + AXI backpressure + Verilator 2,947 x 2 bit-exact + SDF checks
make synth         # Yosys synth_xilinx check (0 DSP48E1, 0 latches)
make site-data     # Rebuild single-source public/data/metrics.json from reports/ and golden/
make test-site     # Run number-consistency, RAG eval, protocol & API parity test suites
make hil           # Interactive ZedBoard hardware-in-the-loop test on serial UART (--mock for offline)
```

> License: [MIT](LICENSE) · Ground-truth paper: [`PS4_ZedRush_Final_Report.pdf`](PS4_ZedRush_Final_Report.pdf) · Environment & tool versions: [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md)
