# PS 4: MAC-Free Bit-Serial Neural Computation Engine (Digilent ZedBoard)

> **Two Complementary Web Apps (`app/` vs. `judge_rag/`):** We intentionally keep both interfaces because they serve different stages of judge verification: **`app/`** is the **Local Studio Server** (`python app/server.py --port 8080`) that compiles and executes real **Verilator C++ Verilog simulation**, **native `-O2` C**, **Python golden**, and **local `pyserial` USB-UART** on this workstation; **`judge_rag/`** is the **Deployed Serverless Vercel Workbench** (`https://ps4-judge-rag.vercel.app`) that runs the bit-exact JavaScript engine in `/api/infer`, connects directly to the ZedBoard in Chrome/Edge via **WebSerial**, and serves the citation-grounded **Judge Q&A RAG**.  
> **LIVE VERCEL END-TO-END APPLICATION:** https://ps4-judge-rag.vercel.app  
> **LOCAL VERILATOR RTL + C STUDIO:** `python app/server.py --port 8080` &rarr; `http://127.0.0.1:8080`  
> **NEW TO THIS REPO?** Read [START_HERE.md](START_HERE.md) first, or browse [docs/README.md](docs/README.md).  
> **Team Members:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`) — Zed Rush (19–20 Dec 2026)

---

## 1. What This Project Is For
An **end-to-end, multiplier-free edge AI hardware/software inference system** targeting the **Digilent ZedBoard (`xc7z020clg484-1`)** at **100 MHz PL clock** for **6-class Human Activity Recognition** (`WALKING`, `WALKING_UPSTAIRS`, `WALKING_DOWNSTAIRS`, `SITTING`, `STANDING`, `LAYING`) on the **UCI HAR** dataset (`561` IMU features &rarr; `64` ReLU hidden neurons &rarr; `6` classes).

- **Zero DSP48E1 slices (`0 / 220`) & zero hardware multipliers (`*`)** (`(* use_dsp = "no" *)`)
- **Runtime precision scaling via slide switch `SW0`:**
  - `SW0 = 1`: **8-bit high-accuracy mode (`W8A8`)** &mdash; `94.88%` accuracy (`2,947` test vectors), `19,106` cycles (`191.06 us`, first AXIS beat to `done_pulse`)
  - `SW0 = 0`: **4-bit fast mode (`W4A4`)** &mdash; `95.22%` accuracy (`2,947` test vectors), `9,874` cycles (`98.74 us`, **`1.935x` E2E / `1.991x` compute+post speedup**)
- **True PS–PL co-design:** All 5 core inference modules execute in PL Verilog; ARM Cortex-A9 PS handles DDR3 vector loading, AXI-DMA MM2S (`0x4040_0000`), AXI4-Lite telemetry (`0x4000_0000`), USB-UART interactive control (`115200 8N1`), and the `-O2` unaccelerated ARM C baseline.

---

## 2. How It Works End-to-End
1. **Golden Quantization (`golden/`):** Float32 MLP (`94.67%`) &rarr; Power-of-two QAT with Straight-Through Estimators (`W8A8` `94.88%`, `W4A4` `95.22%`), converting requantization into pure arithmetic right-shifts (`>>>`) and proving `26-bit` signed accumulators (`±33.55M`) never overflow (`max MAC = 9.19M`). Exports `.mem`/`.coe` BRAM images, `2,947` test vectors, and `sw/model_data.h`.
2. **5-Module Zero-DSP PL Pipeline (`rtl/`):**
   1. `bit_serial_serializer_bram.v`: 32-bit AXI4-Stream RX with `TVALID`/`TREADY` stalls, dual-mode tiled weight BRAMs (`2308×128b` & `2308×64b`), and LSB-first activation bit-plane serializer (`1` weight read held constant for `B` cycles).
   2. `bit_serial_pe_array.v`: `16` parallel MAC-free PEs computing `acc[p] ±= (sext(w[p]) << plane_idx)` using LUT carry chains only (subtracts on MSB `sign_plane` for signed FC1, adds all planes for unsigned post-ReLU FC2).
   3. `precision_ctrl_fsm.v`: 2-FF synchronized `SW0` + AXI4-Lite override sequencing FC1 (`4` tiles &times; `561`) &rarr; Post-Proc &rarr; FC2 (`1` tile &times; `64`) &rarr; ArgMax.
   4. `post_proc_argmax.v`: 2-stage pipelined 26b bias add, ReLU, arithmetic shift `>>>`, saturation, hidden BRAM writeback, and deterministic 6-class ArgMax.
   5. `axi_demo_if.v`: 9-register AXI4-Lite slave (`0x00..0x20`), `0-DSP48` verification flag (`STATUS[4]=1`), 4b/8b cycle tracking, accuracy counters, and ZedBoard `LD[7:0]` LEDs.
3. **Bare-Metal ARM PS Firmware & Boot (`sw/`):**
   - `sw/main.c`: Enables Cortex-A9 Global Timer, runs `N=300` PL vs `-O2` ARM C baseline benchmark over AXI-DMA, polls `SW[7:0]` & `BTN[4:0]` (`C/D/L/R/U`), and serves a non-blocking USB-UART `@JSON` protocol (`PING`, `STATUS`, `RUN`, `BOTH`, `BURST`, `VEC`).
   - `sw/build_sw.py` & `sw/deploy_zedboard.py`: Produces `sw/build/ps4_demo_app.elf` + SD-card bootable `sw/build/BOOT.BIN` (`bootgen`) + 1-click JTAG deployment (`xsdb`).
4. **PS 4 Edge AI Studio (`app/`):**
   - Full web application (`app/server.py` + `app/public/index.html`) driving **real Verilator-compiled Verilog RTL (`app/rtl_infer_runner.cpp`)**, **native `-O2` C baseline (`app/c_infer_runner.c`)**, **Python bit-exact golden reference**, **live ZedBoard USB-UART hardware**, **6×6 confusion matrix batch benchmarks**, and **embedded Judge Defense Q&A RAG**.

---

## 3. Repository Layout
- `app/` — **End-to-End PS 4 Edge AI Studio** (`server.py`, `public/index.html`, `rtl_infer_runner.cpp`, `c_infer_runner.c`, `test_end_to_end.py`)
- `golden/` — UCI HAR loader, float + power-of-two QAT training, exact bit-serial Python reference, `.mem`/`.coe` + vector exporters, `pytest` suite
- `rtl/` — All 5 mandatory PL Verilog modules, `ps4_bitserial_top.v`, and `mac_baseline_ref.v`
- `tb/` — Self-checking unit TBs (`mod1..mod5`), system TB (`tb_ps4_system.v`), Verilator 2,947-sample harness (`verilator_main.cpp`), host C baseline test (`test_c_baseline.c`)
- `vivado/` — Batch Tcl scripts (`package_ip.tcl`, `build_bd_and_impl.tcl`, `compare_mac_vivado.tcl`, `run_yosys_check.py`) & Digilent ZedBoard XDC
- `sw/` — Bare-metal ARM Cortex-A9 firmware (`main.c`, `model_data.h`), Vitis 2026.1 ELF + `BOOT.BIN` builder (`build_sw.py`), JTAG deployer (`deploy_zedboard.py`), UART logger (`uart_capture.py`)
- `tools/` — Single-source data builder (`gen_site_data.py`), IMU extractor validator (`validate_imu_extractor.py`), HIL suite (`hil_test.py`), master report & proof generator (`gen_final_report.py`)
- `proofs/` — Separate per-requirement proof bundle (`01`..`10` + `data/*.csv,json`) mapped to every PDF rule, expected outcome, and review rubric item
- `reports/` — Vivado 2026.1 `summary.json`, `utilization.rpt`, `timing_summary.rpt`, `power.rpt`, `drc.rpt`, `methodology.rpt`, `FINAL_REPORT.md`, Yosys summary, per-module simulation & SDF timing sim logs under `reports/sim/`
- `docs/` — Architecture diagrams, `AUDIT.md`, `PROTOCOL.md`, `HARDWARE_BRINGUP.md`, `QA_CHEATSHEET.md`, `PS4_BitSerial_ZedRush_Final.pptx`, `review1/`
- `judge_rag/` — Vercel Workbench & Judge RAG (`https://ps4-judge-rag.vercel.app`) backed by `public/data/metrics.json`

---

## 4. One-Command Verification Targets (`Makefile`)
```bash
make all        # Run full fail-loud verification gate pipeline
make golden     # Train/verify QAT & bitserial Python reference + pytest
make sim        # Run all 5 module TBs + system Icarus + Verilator 2947x2 + Vivado xsim
make synth      # Run Yosys synth_xilinx DSP=0 & latch=0 check
make impl       # Run Vivado 2026.1 BD + synth + impl + gates + OOC + post-impl SDF timing sim
make fw         # Build Vitis 2026.1 ARM Cortex-A9 -O2 ELF & SD-card BOOT.BIN
make site-data  # Validate 128x6->561 IMU extractor & generate public/data/metrics.json
make test-site  # Run local Studio pytest + Vercel 2947x2 /api/infer + WebSerial + Playwright tests
make report     # Generate reports/FINAL_REPORT.md and separate proofs/* bundle
make hil        # Run physical ZedBoard J14 UART hardware-in-the-loop test -> reports/hil.json
```
