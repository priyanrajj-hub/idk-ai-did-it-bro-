# Project Status — PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Team:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`)  
**Target Board:** Digilent ZedBoard (`xc7z020clg484-1`)  
**Clock Target:** 100 MHz PL (`WNS >= 0 ns`, 0 DSP48E1 slices, 0 inferred latches)  
**Hackathon Timeline:** Zed Rush (DREAM, Amrita Chennai) — 19–20 Dec 2026  

## Phase Tracker

| Phase | Milestone | Status | Notes |
|---|---|---|---|
| Phase 0 | Preflight, tool/extension install, repo & structure | DONE | Vivado 2026.1, Vitis 2026.1, Icarus 12.0, Verilator 5.055, Yosys 0.71, GNU Make, Python deps verified |
| Phase 1 | Golden model (`golden/`) — UCI HAR 561->64->6 W8A8/W4A4 | DONE | Float32 94.67%, W8A8 94.88% (>=92% pass), W4A4 95.22%, 0 mismatches across 2,947/300 checks |
| Phase 2 | Architecture (`docs/`) — Block diagram, bit-width table, plan | DONE | Mermaid + PNG/SVG block diagrams, 5-module bit-width table, 26b accumulator proof, PS/PL split & 3-workstream team plan |
| Phase 3 | RTL (`rtl/`) — 5 core PL modules + top + MAC baseline ref | DONE | Verilator `-Wall` 0 warnings; Yosys `synth_xilinx`: 2,005 LUTs, 812 FFs, 9 RAMB36 + 10 RAMB18, **0 DSP48E1**, **0 Latches** |
| Phase 4 | Verification (`tb/`) — Self-checking unit & 2947-sample system TBs | DONE | All 5 unit TBs + sys VCD + Icarus 20 + Verilator 2,947x2 (8b 94.88% @ 18,544 cyc, 4b 95.22% @ 9,312 cyc, 1.991x, 0 mismatches) + Vivado `xsim` PASS + host `-O2` C baseline `test_c_baseline` 300/300 PASS |
| Phase 5 | Implementation (`vivado/`) — BD, synth, impl, DSP=0 & timing gate | DONE | Bitstream + XSA built at 100 MHz (`WNS = +0.439 ns`, `Fmax = 104.59 MHz`), **0 DSP48E1**, **0 Latches**, 2,883 LUTs (5.42%), 2,708 FFs, 24 BRAM (17.14%); OOC PE16 uses 2.66x fewer LUTs and 3.00x lower dynamic power than LUT-MAC |
| Phase 6 | PS Bare-Metal SW & Boot (`sw/`) — AXI-DMA/Lite driver, Global Timer fix, `-O2` ELF, `BOOT.BIN` | DONE | Fixed `xiltimer` Global Timer start in `sw/main.c`, added full `SW[7:0]`/`BTN[4:0]` + USB-UART `@JSON` command protocol, built `-O2` `sw/build/ps4_demo_app.elf` (662,648 B) + SD-card `sw/build/BOOT.BIN` (4,639,068 B) + `sw/deploy_zedboard.py` |
| Phase 7 | End-to-End Studio App (`app/`), Benchmarks & Docs (`docs/`, `reports/`) | DONE | Built **PS 4 Edge AI Studio** (`app/server.py` + `app/public/index.html`) backed by live Verilator RTL, `-O2` C baseline, Python golden ref, ZedBoard UART bridge & Judge RAG (`app/test_end_to_end.py` + Chromium verified 0 console errors), plus `docs/REVIEW2_CHECKLIST.md` |

## Pending (Physical Hardware Only)
- Connecting the physical Digilent ZedBoard in lab (`python3 sw/deploy_zedboard.py` or SD-card `sw/build/BOOT.BIN`) and capturing live ARM Cortex-A9 vs. PL UART latency via **PS 4 Edge AI Studio (`app/server.py`)** or `sw/uart_capture.py`.
