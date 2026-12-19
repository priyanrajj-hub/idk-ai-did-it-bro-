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
| Phase 4 | Verification (`tb/`) — Self-checking unit & 2947-sample system TBs | DONE | Unified `cycle_count` (`first AXIS beat -> done_pulse`: `19,106` 8b / `9,874` 4b, `1.935x`, rerun `18,544`/`9,312`); all 5 unit TBs + `sys_vcd_1` + `sys_iverilog_20` + `verilator_2947_full` (`0 mismatches` / `5,894` inferences) + `xsim_20` PASS; per-module logs saved to `reports/sim/`. |
| Phase 5 | Implementation (`vivado/`) — BD, synth, impl, DSP=0 & timing gate | IN PROGRESS | Re-running Vivado 2026.1 full impl + `summary.json` + DRC/methodology + Yosys fix + post-impl timing sim (`write_verilog -mode timesim`). |
| Phase 6 | PS Bare-Metal SW & Boot (`sw/`) — AXI-DMA/Lite driver, Global Timer fix, `-O2` ELF, `BOOT.BIN` | FAIL (AUDIT) | Re-build required after `069b199`: `sw/build/ps4_demo_app.elf` is stale (`12:14`) & `sw/build/BOOT.BIN` missing on disk; UART protocol lacks unified `infer`/`set mode`/`sweep`/`regs` JSON verbs. |
| Phase 7 | End-to-End Studio App (`app/`), Benchmarks & Docs (`docs/`, `reports/`) | FAIL (AUDIT) | `app/test_end_to_end.py` failed (`boot_bin_exists=False`); `judge_rag/test_vercel_local.mjs` failed (`Cannot find module 'playwright'`); website has hardcoded metrics instead of `public/data/metrics.json`. |
| **Phase A Audit** | Adversarial audit (`docs/AUDIT.md`) & cycle-count reconciliation | DONE | Reconciled cycle counts & inventoried all failing components. |
| **Phase B RTL & Sim** | RTL unification, `ram_style="block"`, full `reports/sim/` logs | DONE | `rtl/{bit_serial_serializer_bram,precision_ctrl_fsm,ps4_bitserial_top}.v`, `tb/*`, `golden/*` all PASS (`0 mismatches`, exact `19,106` / `9,874` cycles, random `TVALID` gaps + `TREADY` backpressure verified). |

## Currently Failing (Fixing in Phases C–F)
- `vivado/tcl/run_yosys_check.py` Windows PATH fix ready, re-verifying in Phase C along with Vivado reports (`summary.json`, `drc.rpt`, `methodology.rpt`) and post-impl timing simulation.
- `sw/build/BOOT.BIN` missing & `sw/build/ps4_demo_app.elf` stale relative to `sw/main.c`; UART JSON verbs incomplete.
- `judge_rag/test_vercel_local.mjs` Playwright failure & hardcoded metrics across `judge_rag/` and `app/`.

## Blocked (Hardware / External Only)
- On-board physical ZedBoard UART/HIL run (`reports/hil.json`, ARM global timer board speedup) — awaiting physical board connection via `docs/HARDWARE_BRINGUP.md` & `tools/hil_test.py`.
