# Start Here — PS 4: MAC-Free Bit-Serial Neural Computation Engine

> **What is this file?** A one-page plain-English guide to what our project builds, why skipping multiplier circuits helps small battery-powered devices, 3 commands to run everything, and where each file lives.

---

## 1. What Does This Project Do?
This project builds a tiny, low-power AI (`Artificial Intelligence`) motion classifier on a **Digilent ZedBoard** (`XC7Z020-CLG484-1` SoC [`System on Chip`]).

- It reads `561` smartphone motion numbers from the **UCI HAR** (`University of California Irvine Human Activity Recognition`) dataset collected by an **IMU** (`Inertial Measurement Unit` — accelerometer and gyroscope).
- It classifies the motion into **6 activities**: `WALKING`, `WALKING_UPSTAIRS`, `WALKING_DOWNSTAIRS`, `SITTING`, `STANDING`, and `LAYING`.
- It runs a 2-layer **MLP** (`Multi-Layer Perceptron`, a compact neural network) with shape **`561 -> 64 -> 6`** using **ReLU** (`Rectified Linear Unit`) and **ArgMax** (`Argument of the Maximum`, picking the highest class score).
- It splits work cleanly between the **ARM** (`Advanced RISC Machine`) Cortex-A9 **PS** (`Processing System`, software CPU) and the **FPGA** (`Field-Programmable Gate Array`) **PL** (`Programmable Logic`, custom hardware) running at `100 MHz`.

---

## 2. Why Does "No Multipliers" Help Small Battery Devices?
Normal AI chips multiply every input by every weight using **MAC** (`Multiply-Accumulate`) blocks or dedicated **DSP48E1** (`Digital Signal Processing 48-bit`) slices. Those multiplier circuits are large and burn extra power on every clock cycle.

Our **PS 4** (`Problem Statement 4`) engine uses **zero DSP48E1 slices (`0 / 220`)** and **zero hardware `*` multiplier operators**:
- Instead of multiplying `weight * activation` in one giant step, it looks at the activation **one bit at a time** (a **bit-plane**) and only **shifts and adds** the weight when that bit is `1`.
- In Vivado `OOC` (`Out-of-Context`) synthesis (`reports/vivado_metrics.json`), our 16-**PE** (`Processing Element`) bit-serial core uses **`578` LUTs** (`Look-Up Tables`) vs **`1,537` LUTs** for a standard LUT-multiplier array (**`2.66x` smaller**), and **`0.007 W`** vs **`0.021 W`** dynamic power (**`3.00x` lower dynamic power**).
- Flipping slide switch **`SW0`** (`Slide Switch 0`, pin `F22`) switches precision live between:
  - **8-bit high-accuracy mode (`SW0 = 1`, `W8A8` [`8-bit Weights, 8-bit Activations`]):** `94.88%` accuracy on `2,947` test samples (`golden/results.json`), `18,544` cycles (`185.44 us` @ `100 MHz`, simulation).
  - **4-bit fast mode (`SW0 = 0`, `W4A4` [`4-bit Weights, 4-bit Activations`]):** `95.22%` accuracy on `2,947` test samples (`golden/results.json`), `9,312` cycles (`93.12 us` @ `100 MHz`, simulation — **`1.991x` faster**).
- **Important note on board timing:** All simulation, `0-DSP48`, and `100 MHz` timing checks (`WNS = +0.439 ns` [`Worst Negative Slack`]) are verified and complete. Live **ARM Cortex-A9 vs. PL** latency on the physical ZedBoard over **USB-UART** (`Universal Serial Bus to Universal Asynchronous Receiver-Transmitter`) is **`pending`** until plugged into the lab board.

---

## 3. Three Commands to Run
```bash
# 1. Run all verification gates (golden tests, Icarus & Verilator 2,947x2 sims, Yosys 0-DSP48, host C, docs, site tests)
make all

# 2. Launch the interactive local PS 4 Edge AI Studio (real Verilator RTL + C baseline + live ZedBoard UART)
python3 app/server.py --port 8080

# 3. Rebuild docs/08_RESULTS_AND_BENCHMARKS.md and the 7-slide presentation from reports/*.json
make docs
```

---

## 4. File Map

| Path | What It Contains |
|---|---|
| `docs/00_START_HERE.md` .. `docs/09_JUDGE_QA.md` | Plain-English guides: glossary, PS 4 checklist, architecture, shift-and-add walkthrough, PS–PL split, team plan, verification, report-backed benchmarks, and 20 judge Q&As |
| `docs/10_HARDWARE_BRINGUP.md` & `docs/PROTOCOL.md` | Step-by-step ZedBoard lab bring-up (`BOOT.BIN` / `JTAG` [`Joint Test Action Group`]) and `115200 8N1` `UART` `@JSON` protocol |
| `rtl/` | All 5 mandatory **RTL** (`Register-Transfer Level`) Verilog hardware modules + `ps4_bitserial_top.v` + `mac_baseline_ref.v` |
| `tb/` | Self-checking testbenches (`tb_mod1`..`tb_mod5`), system testbench (`tb_ps4_system.v`), Verilator `2,947`-sample C++ runner, and host C test |
| `golden/` | UCI HAR loader, **QAT** (`Quantization-Aware Training`), exact Python bit-serial reference, `.mem`/`.coe` BRAM (`Block Random-Access Memory`) files, `results.json` |
| `sw/` | Bare-metal ARM Cortex-A9 firmware (`main.c`, modular drivers), `model_data.h`, Vitis ELF + SD `BOOT.BIN` builder (`build_sw.py`) |
| `vivado/` | Batch **Tcl** (`Tool Command Language`) scripts (`package_ip.tcl`, `build_bd_and_impl.tcl`, `compare_mac_vivado.tcl`, `run_yosys_check.py`) & ZedBoard **XDC** (`Xilinx Design Constraints`) |
| `reports/` | Vivado utilization/timing/power reports, Yosys `0-DSP48` proof, `ps4_system_wrapper.bit`, simulation logs, and `FINAL_REPORT.md` |
| `tools/` | `gen_docs.py` (builds `08_RESULTS_AND_BENCHMARKS.md`), `gen_site_data.py`, `hil_test.py` (`HIL` [`Hardware-in-the-Loop`] + mock mode) |
| `app/` & `judge_rag/` | Local RTL Studio (`app/server.py`) and live Vercel web demo + grounded Judge Q&A RAG (`judge_rag/`) |
