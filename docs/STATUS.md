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
| Phase 6 | PS Bare-Metal SW & Boot (`sw/`) — AXI-DMA/Lite driver, Global Timer fix, `-O2` ELF, `BOOT.BIN` | FAIL (AUDIT) | Re-build required after `069b199`: `sw/build/ps4_demo_app.elf` is stale (`12:14`) & `sw/build/BOOT.BIN` missing on disk; UART protocol lacks unified `infer`/`set mode`/`sweep`/`regs` JSON verbs. |
| Phase 7 | End-to-End Studio App (`app/`), Benchmarks & Docs (`docs/`, `reports/`) | FAIL (AUDIT) | `app/test_end_to_end.py` failed (`boot_bin_exists=False`); `judge_rag/test_vercel_local.mjs` failed (`Cannot find module 'playwright'`); website has hardcoded metrics instead of `public/data/metrics.json`. |
| **Phase A Audit** | Adversarial audit (`docs/AUDIT.md`) & cycle-count reconciliation | DONE | Verified `golden/` (`4/4`) & sims (`0 mismatches` across `2,947x2`), caught 6 real failures (`run_yosys_check.py` Windows lib PATH crash, missing `BOOT.BIN`, stale Vivado reports/missing timing sim, Playwright failure, hardcoded site metrics, RX-to-`done_pulse` cycle definition gap `18,544` -> `19,106` / `9,312` -> `9,874`). |

## Currently Failing (Fixing in Phases B–F)
- `vivado/tcl/run_yosys_check.py` fails on Windows (`exit 3221225785`: missing `oss-cad-suite\lib` on `PATH` when `yosys.exe` is already in PATH).
- `sw/build/BOOT.BIN` missing & `sw/build/ps4_demo_app.elf` stale relative to `sw/main.c` (`069b199`); `app/test_end_to_end.py` fails on `boot_bin_exists`.
- `judge_rag/test_vercel_local.mjs` fails (`Cannot find module 'playwright'`), hardcoded metrics exist in `judge_rag/` & `app/`.
- Vivado reports lack `reports/summary.json`, `drc.rpt`, `methodology.rpt`, and clean post-implementation timing simulation (`write_verilog -mode timesim`).
- RTL `cycle_count` currently omits AXI-Stream RX load cycles (`first AXIS beat -> done_pulse`).

## Blocked (Hardware / External Only)
- On-board physical ZedBoard UART/HIL run (`reports/hil.json`, ARM global timer board speedup) — awaiting physical board connection via `docs/HARDWARE_BRINGUP.md` & `tools/hil_test.py`.
