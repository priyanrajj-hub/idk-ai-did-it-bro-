# Project Status — PS 4: MAC-Free Bit-Serial Neural Computation Engine

**Team:** PRIYANRAJ J (`CCE25020`), MAHADEVAN MS (`CCE25004`)  
**Target Board:** Digilent ZedBoard (`xc7z020clg484-1`)  
**Clock Target:** 100 MHz PL (`WNS >= 0 ns`, 0 DSP48E1 slices, 0 inferred latches)  
**Hackathon Timeline:** Zed Rush (DREAM, Amrita Chennai) — 19–20 Dec 2026  

## Phase Tracker

| Phase | Milestone | Status | Notes |
|---|---|---|---|
| Phase 0 | Preflight, tool/extension install, repo & structure | DONE | Lab PC: Vivado 2026.1, Vitis 2026.1, Icarus 12.0, Verilator 5.055, prior Yosys 0.71. Linux host (`d02db54`): Icarus + Yosys 0.66 verified (`docs/BASELINE.md`) |
| Phase 1 | Golden model (`golden/`) — UCI HAR 561->64->6 W8A8/W4A4 | DONE | Float32 94.67%, W8A8 94.88% (>=92% pass), W4A4 95.22%, 0 mismatches across 2,947/300 checks |
| Phase 2 | Architecture (`docs/`) — Block diagram, bit-width table, plan | DONE | Mermaid + PNG/SVG block diagrams, 5-module bit-width table, 26b accumulator proof, PS/PL split & 3-workstream team plan |
| Phase 3 | RTL (`rtl/`) — 5 core PL modules + top + MAC baseline ref | DONE | Verilator `-Wall` 0 warnings; live Yosys 0.66 `synth_xilinx` (`reports/yosys_synth_summary.json`): **`2,112` LUT / `805` FF / `9 RAMB36 + 11 RAMB18` / `0` DSP48E1 / `0` Latch** (prior Yosys 0.71 snapshot recorded `2,005` LUT / `812` FF / `9 RAMB36 + 10 RAMB18`; `reports/dsp_check.txt` notes `2,014` LUT / `805` FF) |
| Phase 4 | Verification (`tb/`) — Self-checking unit & 2947-sample system TBs | DONE | Unified `cycle_count` (`first AXIS beat -> done_pulse`: `19,106` 8b / `9,874` 4b, `1.935x`, rerun `18,544`/`9,312`); all 5 unit TBs + `sys_vcd_1` + `sys_iverilog_20` + `verilator_2947_full` (`0 mismatches` / `5,894` inferences) + `xsim_20` PASS; per-module logs saved to `reports/sim/`. |
| Phase 5 | Implementation (`vivado/`) — BD, synth, impl, DSP=0 & timing gate | DONE (with OOC hold caveat) | Vivado 2026.1 fresh impl PASSED all hard gates (`DSP48=0/220`, `Latches=0`, `WNS=+1.413 ns`, `TNS=0.0`, `WHS=+0.030 ns`, `Fmax=116.46 MHz`, `2,879 LUT 5.41%`, `2,701 FF 2.54%`, `24.5 BRAM 17.5%`, `0` crit warn/DRC err) + routed post-impl SDF timing sim (`29,030` checks, `0` top-level X-states, `19,106`/`9,874` cyc PASS — **honest caveat: `97 $hold` warnings** on `RAMB18E1.v` in `act_hid_mem_reg`, `340 ps` vs `405 ps` limit; see `docs/07_VERIFICATION.md`) + Yosys 0.66 DSP=0 PASS. |
| Phase 6 | PS Bare-Metal SW & Boot (`sw/`) — AXI-DMA/Lite driver, Global Timer fix, `-O2` ELF, `BOOT.BIN` | DONE | Fixed Vitis `COUNTS_PER_SECOND` 4x clock divider bug (`PS4_GTIMER_HZ`), added boot self-test, UART line-overflow JSON error, and `BTNC`/`burst` `SW0` restore; rebuilt ELF + `BOOT.BIN` in `sw/build/` and `release/`. |
| Phase 7 | End-to-End Studio App (`app/`), Benchmarks & Docs (`docs/`, `reports/`) | DONE | Rebuilt `BENCHMARKS.md`, `PS4_BitSerial_ZedRush_Final.pptx`, `FINAL_REPORT.md` & `proofs/`. |
| **Phase A Audit** | Adversarial audit (`docs/AUDIT.md`) & cycle-count reconciliation | DONE | Reconciled cycle counts & inventoried all failing components. |
| **Phase B RTL & Sim** | RTL unification, `ram_style="block"`, full `reports/sim/` logs | DONE | `rtl/*`, `tb/*`, `golden/*` all PASS (`0 mismatches`, exact `19,106` / `9,874` cycles, random `TVALID` gaps + `TREADY` backpressure verified). |
| **Phase C Vivado & Timing Sim** | Hard gates, DRC/methodology, `summary.json`, SDF timing sim | DONE | `reports/summary.json`, `utilization.rpt`, `timing_summary.rpt`, `power.rpt`, `drc.rpt`, `methodology.rpt`, `reports/sim/post_impl_timing_sim.log` verified cleanly. |
| **Phase D Firmware & HIL** | Bare-metal C (`-O2`), UART JSON protocol, `BOOT.BIN`, standalone PS/PL/C ELFs, `tools/hil_test.py` | DONE | Verified `ps_only_bench.elf`, `pl_only_bench.elf`, `ps4_demo_app.elf`, `BOOT.BIN`, `sw/c_standalone_bench.c` (`300/300`), and live `COM14` HIL capture (`reports/hil.json`, `50/50` bit-exact, `1.22x`/`2.36x` PL vs ARM) |
| **Phase E Website & Studio** | Single-source `metrics.json`, bit-exact `/api/infer`, Live IMU + WebSerial + Playwright | DONE | `tools/gen_site_data.py` -> `metrics.json`; `pytest app/test_end_to_end.py` PASS (Verilator WSL bridge + C baseline); `test_vercel_local.mjs` Chromium Playwright PASS (`2947x2` 0 mismatches, 100-vec CM, WebSerial mock, Live IMU fallback, mobile 390px, 0 console errors); `vercel build` PASS (`includeFiles` verified). |
| **Phase F One-Command Proof** | `Makefile`, `FINAL_REPORT.md`, `proofs/`, `HARDWARE_BRINGUP.md`, Review 3 PPT | DONE | Generated `reports/BENCHMARKS.md`, `docs/PS4_BitSerial_ZedRush_Final.pptx`, `reports/FINAL_REPORT.md`, `docs/VITIS_PS_PL_C_BENCHMARKS.md`, and 14 structured `proofs/*` files cleanly. |

## Currently Failing / Remaining
- **OOC timing-sim caveat:** `reports/sim/post_impl_timing_sim.log` logs **97 `$hold` warnings** on `RAMB18E1.v` inside `act_hid_mem_reg` (`340 ps` vs `405 ps` limit) despite `0` top-level X-states and full-SoC STA `WHS = +0.030 ns` (targeted for `v2-upgrade` via `ram_style = "distributed"` on `act_hid_mem`).
- **Release binaries:** `release/` tracks `ps4_system_wrapper.bit`, `ps4_system_wrapper.xsa`, `ps4_demo_app.elf`, `BOOT.BIN`, and `SHA256SUMS.txt` alongside `docs/board_evidence/` (`10` photos/screenshots, `demo_sw0_live_toggle.mp4`, and calibrated `reports/hil.json`).
- **Calibrated Hardware Verification (`reports/hil.json`):** Captured live on `COM14` (`50/50` vectors bit-exact, `0` DSP48E1, ARM `-O2` `232.7 us`/`233.0 us` vs PL `191.0 us`/`98.7 us`, **`1.22x` (8b) / `2.36x` (4b)**). Standalone Vitis workspace ready at `C:\ps4_vitis_bench_ws`.

## Blocked (Hardware / External Only)
- Optional live JTAG launch inside Vitis IDE (`ps_only_bench.elf` / `pl_only_bench.elf`) only requires plugging `J17 PROG` alongside `J14 UART` (`COM14`).
