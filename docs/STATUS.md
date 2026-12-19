# Project Status — PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Target Board:** Digilent ZedBoard (`xc7z020clg484-1`)  
**Clock Target:** 100 MHz PL (`WNS >= 0 ns`, 0 DSP48E1 slices, 0 inferred latches)  
**Hackathon Timeline:** Zed Rush (DREAM, Amrita Chennai) — 19–20 Dec 2026  

## Phase Tracker

| Phase | Milestone | Status | Notes |
|---|---|---|---|
| Phase 0 | Preflight, tool/extension install, repo & structure | DONE | All tools, Python deps (`torch 2.16.0+cpu`, `cocotb 2.1.0`, `pyserial`), `gh 2.108.0`, and Open VSX extensions installed & verified |
| Phase 1 | Golden model (`golden/`) — UCI HAR 561->64->6 W8A8/W4A4 | IN PROGRESS | Running dataset download, float & QAT training, bit-serial equivalence assertions, vector export |
| Phase 2 | Architecture (`docs/`) — Block diagram, bit-width table, plan | PENDING | Review 1 target |
| Phase 3 | RTL (`rtl/`) — 5 core PL modules + top + MAC baseline ref | PENDING | Review 1 skeleton -> Review 2 full RTL |
| Phase 4 | Verification (`tb/`) — Self-checking unit & 2947-sample system TBs | PENDING | Review 2 target |
| Phase 5 | Implementation (`vivado/`) — BD, synth, impl, DSP=0 & timing gate | PENDING | Review 2/3 target |
| Phase 6 | PS Bare-Metal SW (`sw/`) — AXI-DMA/Lite driver, ARM baseline, UART | PENDING | Review 3 target |
| Phase 7 | Benchmarks & 7-slide PPT (`docs/`, `reports/`) | PENDING | Review 3 target |

## Done
- Audited Windows 11 environment, Vivado 2026.1 (`E:\2026.1\Vivado`), Vitis 2026.1 (`E:\2026.1\Vitis`), ARM GCC 13.4.0, GNU Make 4.2.1, Icarus Verilog 12.0, Verilator 5.055, Yosys 0.71+140, GTKWave 4.0.0.
- Installed `torch 2.16.0+cpu`, `cocotb 2.1.0`, `pyserial 3.5`, `gh 2.108.0`, and Open VSX HDL/waveform extensions (`mshr-h.veriloghdl`, `teros-technology.teroshdl`, `surfer-project.surfer`, `ms-vscode.cmake-tools`, `tamasfe.even-better-toml`, `mechatroner.rainbow-csv`, `ms-toolsai.jupyter`).
- Cloned `https://github.com/priyanrajj-hub/idk-ai-did-it-bro-.git` into `ps4-bitserial/`, fetched official Digilent `Zedboard-Master.xdc`, created `Makefile`, `.gitignore`, `docs/PLAN.md`, `README.md`.

## In Progress
- Phase 1 golden model training and vector export (`golden/run_golden.py`).

## Blocked
- None.
