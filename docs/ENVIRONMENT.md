# Toolchain & Environment Specification (`docs/ENVIRONMENT.md`)

Reproducibility reference for **PS 4: MAC-Free Bit-Serial Neural Computation Engine** (`Digilent ZedBoard xc7z020clg484-1`).

---

## 1. Observed Hardware & Simulation Tools

| Tool | Exact Verified Version | Purpose | Required for `check-local`? |
|---|---|---|---|
| **AMD Xilinx Vivado** | `Vivado v2026.1 (64-bit)` | IP packaging, Block Design, Synth, Impl, Bitstream/XSA, `xsim` + SDF timing sim | No (`make impl` / `xsim` only) |
| **AMD Xilinx Vitis / XSDB / Bootgen** | `Vitis v2026.1 (64-bit)` (`SW Build 6511674`) | Standalone ARM Cortex-A9 BSP, `-O2` `ps4_demo_app.elf`, `BOOT.BIN`, JTAG `xsdb` | No (`make fw` / `deploy` only) |
| **Python** | `Python 3.13.7` | Golden training/reference, scripts, pytest, local Studio server | **Yes** |
| **GNU Make** | `4.3` (Linux/WSL) / Vitis `gnuwin/bin/make.exe` (Windows) | One-command build & gate orchestration | **Yes** |
| **Icarus Verilog (`iverilog`)** | `12.0 (devel s20150603-1539-g2693dd32b)` | Self-checking module unit TBs (`mod1..5`) & 20-vector system TB | **Yes** |
| **Verilator (`verilator_bin`)** | `5.055 devel rev v5.054-449-g0697660a6` | Full `2,947 x 2` hardware-vs-golden verification & Studio RTL engine | **Yes** |
| **Yosys (`yosys`)** | `Yosys 0.71+140 (git sha1 0aea618d4)` | Open-source `synth_xilinx` `DSP48E1 == 0` and latch check | **Yes** |
| **Node.js** | `v24.18.0` (Vercel project configured for `24.x`) | Serverless API handlers (`judge_rag/api/*.mjs`), `test_vercel_local.mjs` | **Yes** |
| **Playwright + Chromium** | WSL Chromium + Playwright Node module | Headless desktop (`1400x900`) & mobile (`390x844`) UI + WebSerial mock tests | Optional (UI suite) |
| **Git / GCC** | `git 2.54.0.windows.1`, `g++ (Ubuntu 11.4.0)` | Repo version control & Verilator/C baseline compilation | **Yes** |

---

## 2. Pinned Python Dependencies (`requirements.txt`)

Installed and tested inside a clean virtual environment:
- `numpy==2.5.4`
- `pandas==3.1.1`
- `scikit-learn==1.9.1`
- `torch==2.16.0+cpu` (from PyTorch CPU wheel index)
- `pytest==9.1.1`
- `pyserial==3.5`
- `python-pptx==1.0.2`
- `matplotlib==3.11.2`

---

## 3. Quick Reproducibility Setup (Fresh Clone)

```bash
git clone https://github.com/priyanrajj-hub/idk-ai-did-it-bro-.git ps4-bitserial
cd ps4-bitserial
python3 -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
make check-local            # Runs golden, sim, synth, hil-mock, docs, site-data, test-site, report
```
