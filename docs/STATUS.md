# Project Status — PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Target Board:** Digilent ZedBoard (`xc7z020clg484-1`)  
**Clock Target:** 100 MHz PL (`WNS >= 0 ns`, 0 DSP48E1 slices, 0 inferred latches)  
**Hackathon Timeline:** Zed Rush (DREAM, Amrita Chennai) — 19–20 Dec 2026  

## Phase Tracker

| Phase | Milestone | Status | Notes |
|---|---|---|---|
| Phase 0 | Preflight, tool/extension install, repo & structure | DONE | Vivado 2026.1, Vitis 2026.1, Icarus 12.0, Verilator 5.055, Yosys 0.71, GNU Make, Python & Open VSX deps verified |
| Phase 1 | Golden model (`golden/`) — UCI HAR 561->64->6 W8A8/W4A4 | DONE | Float32 94.67%, W8A8 94.88% (>=92% pass), W4A4 95.22%, 0 mismatches across 2,947/300 checks; .mem/.coe/vectors & `sw/model_data.h` exported |
| Phase 2 | Architecture (`docs/`) — Block diagram, bit-width table, plan | DONE | Mermaid + PNG/SVG block diagrams, 5-module bit-width table, 26b accumulator proof, PS/PL split & 3-person plan |
| Phase 3 | RTL (`rtl/`) — 5 core PL modules + top + MAC baseline ref | IN PROGRESS | Implementing zero-DSP48, synchronous-reset Verilog modules |
| Phase 4 | Verification (`tb/`) — Self-checking unit & 2947-sample system TBs | PENDING | Review 2 target |
| Phase 5 | Implementation (`vivado/`) — BD, synth, impl, DSP=0 & timing gate | PENDING | Review 2/3 target |
| Phase 6 | PS Bare-Metal SW (`sw/`) — AXI-DMA/Lite driver, ARM baseline, UART | PENDING | Review 3 target |
| Phase 7 | Benchmarks & 7-slide PPT (`docs/`, `reports/`) | PENDING | Review 3 target |

## Done
- **Phase 0:** Cloned repo, scaffolded directories, installed `torch 2.16.0+cpu`, `cocotb 2.1.0`, `pyserial`, `gh`, Open VSX extensions, and official Digilent `Zedboard-Master.xdc`.
- **Phase 1:** Trained Float32 (94.67%), W8A8 (94.88%, shifts `11,7`), and W4A4 (95.22%, shifts `7,3`) MLPs on UCI HAR (`561->64->6`). Verified exact bit-level match between PyTorch integer inference and explicit bit-serial Python reference, proved 26-bit signed accumulator headroom (`9,191,424` worst-case vs `33,554,431` max), and generated `.mem`/`.coe`, 300 detailed + 2,947 full vectors, and `sw/model_data.h`.
- **Phase 2:** Produced `docs/ARCHITECTURE.md`, `docs/block_diagram.mmd`, `docs/block_diagram.png`, and `docs/block_diagram.svg`.

## In Progress
- **Phase 3:** Writing all 5 core PL modules (`rtl/`), `ps4_bitserial_top.v`, and `mac_baseline_ref.v`.

## Blocked
- None.
