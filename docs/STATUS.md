# Project Status — PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Team:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`)  
**Target Board:** Digilent ZedBoard (`xc7z020clg484-1`)  
**Clock Target:** 100 MHz PL (`WNS >= 0 ns`, 0 DSP48E1 slices, 0 inferred latches)  
**Hackathon Timeline:** Zed Rush (DREAM, Amrita Chennai) — 19–20 Dec 2026  

## Phase Tracker

| Phase | Milestone | Status | Notes |
|---|---|---|---|
| Phase 0 | Preflight, tool/extension install, repo & structure | DONE | Vivado 2026.1, Vitis 2026.1, Icarus 12.0, Verilator 5.055, Yosys 0.71, GNU Make, Python & Open VSX deps verified |
| Phase 1 | Golden model (`golden/`) — UCI HAR 561->64->6 W8A8/W4A4 | DONE | Float32 94.67%, W8A8 94.88% (>=92% pass), W4A4 95.22%, 0 mismatches across 2,947/300 checks |
| Phase 2 | Architecture (`docs/`) — Block diagram, bit-width table, plan | DONE | Mermaid + PNG/SVG block diagrams, 5-module bit-width table, 26b accumulator proof, PS/PL split & 3-workstream team plan |
| Phase 3 | RTL (`rtl/`) — 5 core PL modules + top + MAC baseline ref | DONE | Verilator `-Wall` 0 warnings; Yosys `synth_xilinx`: 2,005 LUTs, 812 FFs, 9 RAMB36 + 10 RAMB18, **0 DSP48E1**, **0 Latches** |
| Phase 4 | Verification (`tb/`) — Self-checking unit & 2947-sample system TBs | DONE | All 5 unit TBs + sys VCD + Icarus 20 + Verilator 2,947x2 (8b 94.88% @ 18,544 cyc, 4b 95.22% @ 9,312 cyc, 1.991x, 0 mismatches) + Vivado `xsim` PASS |
| Phase 5 | Implementation (`vivado/`) — BD, synth, impl, DSP=0 & timing gate | DONE | Bitstream + XSA built at 100 MHz (`WNS = +0.439 ns`, `Fmax = 104.59 MHz`), **0 DSP48E1**, **0 Latches**, 2,883 LUTs (5.42%), 2,708 FFs, 24 BRAM (17.14%); OOC PE16 uses 2.66x fewer LUTs and 3.00x lower dynamic power than LUT-MAC |
| Phase 6 | PS Bare-Metal SW (`sw/`) — AXI-DMA/Lite driver, ARM baseline, UART | DONE | Built `sw/build/ps4_demo_app.elf` (627,008 B) via Vitis 2026.1 headless CLI; verified `xparameters.h` (`PS4=0x40000000`, `DMA=0x40400000`, `GPIO=0x41200000`); ARM vs PL UART timer awaiting board capture |
| Phase 7 | Benchmarks & 7-slide PPT (`docs/`, `reports/`) | DONE | Generated `reports/BENCHMARKS.md`, benchmark charts (`docs/charts/*.png`), `docs/QA_CHEATSHEET.md`, and `docs/PS4_BitSerial_ZedRush_Final.pptx` strictly from observed reports (board UART/ARM numbers marked `pending` until live run) |

## Done
- **Phase 0:** Cloned repo, scaffolded directories, installed `torch 2.16.0+cpu`, `cocotb 2.1.0`, `pyserial`, `gh`, Open VSX extensions, and official Digilent `Zedboard-Master.xdc`.
- **Phase 1:** Trained Float32 (94.67%), W8A8 (94.88%), and W4A4 (95.22%) MLPs on UCI HAR (`561->64->6`). Verified exact bit-level match and generated `.mem`/`.coe`, vectors, and `sw/model_data.h`.
- **Phase 2:** Produced `docs/ARCHITECTURE.md` and `docs/block_diagram.{mmd,png,svg}`.
- **Phase 3:** Implemented all 5 core PL Verilog modules + `ps4_bitserial_top.v` + `mac_baseline_ref.v`. Confirmed 0 Verilator lint warnings and Yosys `synth_xilinx` `DSP48E1=0`, `LATCH=0` (and 3.06x smaller PE LUT area vs LUT-MAC).
- **Phase 4:** Verified all 5 unit TBs (Icarus), 1-sample VCD + waveform plots, 20-sample system TB (Icarus & Vivado `xsim`), and all 2,947 UCI HAR vectors in both 8b (`94.88%` @ `18,544` cyc) and 4b (`95.22%` @ `9,312` cyc, `1.991x` speedup, `0 mismatches`) in Verilator C++.
- **Phase 5:** Packaged custom IP (`ps4_bitserial_top`), synthesized & implemented Zynq7 BD + custom IP at 100 MHz (`WNS = +0.439 ns`, `Fmax = 104.59 MHz`), verified **0 DSP48E1** and **0 Latches**, exported `.bit` and `.xsa`, and completed OOC PE16 vs LUT-MAC/DSP-MAC area & power benchmarks.
- **Phase 6:** Built bare-metal ARM Cortex-A9 ELF (`sw/build/ps4_demo_app.elf`, 627,008 B) via Vitis 2026.1 headless CLI, verified `xparameters.h` peripheral bindings (`0x40000000` / `0x40400000` / `0x41200000`), and prepared `sw/uart_capture.py`.
- **Phase 7:** Generated `reports/BENCHMARKS.md`, `docs/charts/bench_accuracy.png`, `docs/charts/bench_cycles_and_area.png`, `docs/QA_CHEATSHEET.md`, and the 7-slide presentation `docs/PS4_BitSerial_ZedRush_Final.pptx`.
- **Review 1 Pack:** Added `golden/results.json`, `golden/test_golden.py` (`pytest` 4/4 PASS), `tb/vectors/{mode8,mode4,README.md}`, `docs/partition_and_plan.md`, `reports/dsp_check.txt`, `reports/mod1_sim.log`, and `docs/review1/{review1_summary.md,pitch_and_qa.md,review1.pptx}`.

## In Progress
- None (all software, RTL, simulation, Vivado bitstream/XSA, Vitis ELF, Review 1 pack, and Final PPTX deliverables are complete and verified; only physical ZedBoard UART capture via `sw/uart_capture.py` remains pending hardware connection).

## Blocked
- None.
