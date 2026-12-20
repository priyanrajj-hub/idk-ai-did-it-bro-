# Review 2 (25 Marks) & Review 3 (60 Marks) Readiness Guide — PS 4

**Team:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`)  
**Target Board:** Digilent ZedBoard (`xc7z020clg484-1` @ 100 MHz PL Clock)  
**End-to-End Live Vercel App:** https://ps4-judge-rag.vercel.app (`judge_rag/` — Serverless HW+SW Bit-Serial Engine, WebSerial ZedBoard Control, 2,947-Sample Benchmarks & Judge RAG)  
**End-to-End Local RTL Studio:** `python3 app/server.py --port 8080` (`http://127.0.0.1:8080` — Real Verilator C++ RTL + `gcc -O2` C Baseline + `pyserial`)

---

## 1. Review 2 Rubric Mapping (25 / 25 Marks — 10:00 PM Audit)

| Rubric Criterion | Max | Status | Proof Artifacts & Commands |
|---|---:|:---:|---|
| **Simulation & Testbench Verification** | **8** | **DONE** | All **5/5** self-checking module unit TBs (`tb_mod1`..`tb_mod5`, with AXI-Stream `TVALID`/`TREADY` stalls & skewed AXI4-Lite AW/W) + 20-sample system TB (`iverilog` & Vivado `xsim`) + full **2,947 x 2** Verilator C++ RTL verification (`0 mismatches` out of `5,894` inferences). Verify anytime: `python3 tb/run_sims.py --tool all` |
| **RTL Quality & Coding Discipline** | **6** | **DONE** | Synchronous active-low `rst_n`, zero inferred latches (`0` in Vivado & Yosys), proper BRAM inference (`24.5 / 140` `RAMB36` equiv = `17.50%`), **0 DSP48E1 slices** (`(* use_dsp = "no" *)`, zero `*` operators). Proof: `reports/dsp_check.txt`, `reports/yosys_synth_summary.json`, `reports/summary.json` |
| **Synthesis & Resource Check** | **5** | **DONE** | Fits easily in `XC7Z020`: `2,879 / 53,200` LUTs (`5.41%`), `2,701 / 106,400` FFs (`2.54%`), `24.5 / 140` BRAMs (`17.50%`), `0 / 220` DSP48E1, **`WNS = +1.413 ns` (`Fmax = 116.46 MHz`)**, `post_impl_timing_sim` `PASS` (`0 X-states`, `29,030` checks). Proof: `reports/utilization.rpt`, `reports/timing_summary.rpt`, `reports/summary.json` |
| **PS–PL Integration & Live Demo Path** | **6** | **DONE** | Packaged Custom IP (`ps4_bitserial_top`), Zynq7 BD (`ps7_0` + `axi_dma_0` + `axi_gpio_0` + `ps4_core_0`), official Digilent XDC, `.bit` + `.xsa` + `-O2` bare-metal ELF (`sw/build/ps4_demo_app.elf`) + SD-card **`sw/build/BOOT.BIN`** + 1-click JTAG script (`sw/deploy_zedboard.py`) + **PS 4 Edge AI Studio (`app/server.py`)** supporting live ZedBoard UART & Verilator RTL! |

---

## 2. Review 3 Live Demo Flow (60 Marks — Tomorrow 9:00 AM)

### Option A: SD Card Standalone Boot (Fastest on ZedBoard)
1. Copy `sw/build/BOOT.BIN` onto the root of a FAT32 microSD card.
2. Set ZedBoard boot jumpers (`JP7..JP11`) to **SD Card Boot** (`MIO[5:4] = 11`).
3. Connect **J14 USB-UART** (`115200 8N1`) to laptop and power on ZedBoard.

### Option B: One-Click JTAG Launch (`xsdb` 2026.1)
1. Connect JTAG (`J17`) + USB-UART (`J14`) and power on ZedBoard.
2. Run: `python3 sw/deploy_zedboard.py`

### Option C: Interactive End-to-End Studio UI (`http://127.0.0.1:8080`)
1. Run `python3 app/server.py --port 8080` and open `http://127.0.0.1:8080`.
2. **Local Studio (`app/public/index.html` — 3 tabs):** **Tab 1 (`Workbench`)** (connect UART or run real Verilator RTL + C Baseline, flip `SW0` 8-bit vs 4-bit, see `LD[7:0]` LEDs, logits, hidden heatmap) -> **Tab 2 (`Dataset & Verilator`)** (batch confusion matrix & RTL benchmark) -> **Tab 3 (`Hardware & Code`)** (architecture diagrams & Vivado/Yosys proofs).
3. **Vercel Web App (`judge_rag/public/index.html` — 4 tabs):** Adds **Tab 4 (`Judge Q&A`)** for citation-backed Q&A RAG alongside `Workbench`, `Dataset & Matrix`, and `Hardware & Code`.

### Physical Board Controls for Judges
- **`SW0` (Pin `F22`):** Toggle dynamically between **4-bit fast mode (`0`: 9,874 E2E cyc = 98.74 us)** and **8-bit high-accuracy mode (`1`: 19,106 E2E cyc = 191.06 us)** (`1.935x` end-to-end speedup from first AXIS beat to `done_pulse`).
- **`SW[7:1]`:** Dial sample index (`0..299` step `2`) directly on DIP switches.
- **`BTNC`:** Run 50-vector burst benchmark (PL vs ARM) in current `SW0` mode.
- **`BTND`:** Run side-by-side **8-bit vs 4-bit** comparison on current sample.
- **`BTNU` / `BTNL`:** Step next / previous test sample and run live inference.
- **`BTNR`:** Run full 300-vector PL vs ARM Cortex-A9 C baseline sweep.
- **`LD[7:0]`:** `LD[2:0] = pred_class`, `LD[3] = mode (8b=1)`, `LD[4] = match`, `LD[5] = busy`, `LD[6] = done_toggle`, `LD[7] = 1 (0-DSP48 Active)`.
