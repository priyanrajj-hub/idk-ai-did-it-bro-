# PS 4: MAC-Free Bit-Serial Neural Computation Engine (Digilent ZedBoard)

> **LIVE VERCEL JUDGE Q&A RAG APP:** https://ps4-judge-rag.vercel.app  
> **Vercel Dashboard:** https://vercel.com/priyanraj/ps4-judge-rag | **Code Folder:** [judge_rag/](judge_rag/)  
> **Review 1 PPT Download:** [REVIEW 1 PPT/Review1_PS4_BitSerial.pptx](REVIEW%201%20PPT/Review1_PS4_BitSerial.pptx)  
> **Team Members:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`) — Zed Rush (19–20 Dec 2026)

## Overview
Area-optimized **561 -> 64 -> 6** MLP inference accelerator for UCI HAR (6 human activity classes) targeting the **Digilent ZedBoard (`xc7z020clg484-1`)** at **100 MHz PL clock** using:
- **Zero DSP48E1 slices & zero hardware multipliers (`*`)** (`(* use_dsp = "no" *)`)
- **Bit-serial shift-and-add/sub PE array** (`P = 16` PEs, 26-bit overflow-free accumulators)
- **Runtime precision scaling via slide switch `SW0`**:
  - `SW0 = 1`: 8-bit high-accuracy mode (**W8A8**, `B = 8` planes)
  - `SW0 = 0`: 4-bit fast mode (**W4A4**, `B = 4` planes, ~2x lower latency)
- **True PS–PL co-design**: All 5 core inference modules in Verilog PL; ARM Cortex-A9 PS handles weight/vector DMA loading, AXI4-Lite orchestration, UART live demo, and the unaccelerated C baseline.

## Repository Layout
- `docs/` — Architecture diagrams, bit-width tables, `STATUS.md`, `PLAN.md`, Q&A cheat sheet, 7-slide PPTX
- `golden/` — UCI HAR dataset loader, float + power-of-two QAT training, exact bit-serial Python reference, `.mem`/`.coe` + vector exporters
- `rtl/` — 5 mandatory PL Verilog modules, `ps4_bitserial_top.v`, and `mac_baseline_ref.v` (area/power baseline only)
- `tb/` — Self-checking testbenches + AXI-Stream stall tests + 2,947-sample full-system verification
- `vivado/` — Batch Tcl scripts (`create_project`, block design, synth, impl, automated DSP=0/WNS>=0/no-latch gate) and official Digilent ZedBoard XDC
- `sw/` — Bare-metal ARM Cortex-A9 C application (`main.c`, AXI-DMA/AXI4-Lite driver, unaccelerated C baseline, UART demo) and generated `model_data.h`
- `reports/` — Synthesis/implementation utilization, timing, power, DSP=0 proof, and PL vs. ARM benchmark tables

## Quick Commands
On Windows, ensure `E:\2026.1\Vivado\gnuwin\bin` is in `PATH` or invoke `E:\2026.1\Vivado\gnuwin\bin\make.exe`:
```powershell
make golden       # Train float/W8A8/W4A4 models, verify exact integer ref, export .mem/.coe/vectors & sw/model_data.h
make sim          # Run self-checking Icarus Verilog testbenches (all 5 modules + full system)
make synth_check  # Run Yosys synth_xilinx DSP=0 & zero-multiplier structural check
make vivado       # Run Vivado 2026.1 batch synth + impl + timing/utilization/power reports + hard gates
make sw           # Build bare-metal ARM Cortex-A9 ELF (if Vitis/arm-none-eabi toolchain configured)
make docs         # Build benchmark charts and 7-slide presentation
```
