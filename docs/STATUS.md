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
| Phase 6 | PS Bare-Metal SW & Boot (`sw/`) — AXI-DMA/Lite driver, Global Timer fix, `-O2` ELF, `BOOT.BIN` | DONE (regen on lab PC) | Code complete; `.bit`/`.xsa`/`.elf`/`BOOT.BIN` are **gitignored** so regenerate on the lab PC (`docs/RUN_ON_LAB_PC.md`). Unified UART J14 JSON protocol (`docs/PROTOCOL.md`) + `tools/hil_test.py` (mock protocol test PASS). |
| Phase 7 | End-to-End Studio App (`app/`), Benchmarks & Docs (`docs/`, `reports/`) | DONE | Rebuilt `BENCHMARKS.md`, `PS4_BitSerial_ZedRush_Final.pptx`, `FINAL_REPORT.md` & `proofs/`. |
| **Phase A Audit** | Adversarial audit (`docs/AUDIT.md`) & cycle-count reconciliation | DONE | Reconciled cycle counts & inventoried all failing components. |
| **Phase B RTL & Sim** | RTL unification, `ram_style="block"`, full `reports/sim/` logs | DONE | `rtl/*`, `tb/*`, `golden/*` all PASS (`0 mismatches`, exact `19,106` / `9,874` cycles, random `TVALID` gaps + `TREADY` backpressure verified). |
| **Phase C Vivado & Timing Sim** | Hard gates, DRC/methodology, `summary.json`, SDF timing sim | DONE | `reports/summary.json`, `utilization.rpt`, `timing_summary.rpt`, `power.rpt`, `drc.rpt`, `methodology.rpt`, `reports/sim/post_impl_timing_sim.log` verified cleanly. |
| **Phase D Firmware & HIL** | Bare-metal C (`-O2`), UART JSON protocol, `BOOT.BIN`, `tools/hil_test.py` | DONE (on-board HIL pending) | Verified ELF, `BOOT.BIN`, `deploy_zedboard.py --dry-run`, `tools/test_hil_protocol.py`. |
| **Phase E Website & Studio** | Single-source `metrics.json`, bit-exact `/api/infer`, Live IMU + WebSerial + Playwright | DONE | `tools/gen_site_data.py` -> `metrics.json`; `pytest app/test_end_to_end.py` PASS (Verilator WSL bridge + C baseline); `test_vercel_local.mjs` Chromium Playwright PASS (`2947x2` 0 mismatches, 100-vec CM, WebSerial mock, Live IMU fallback, mobile 390px, 0 console errors); `vercel build` PASS (`includeFiles` verified). |
| **Phase F One-Command Proof** | `Makefile`, `FINAL_REPORT.md`, `proofs/`, `HARDWARE_BRINGUP.md`, Review 3 PPT | DONE (artifacts) / PENDING-ON-BOARD | Generated `reports/BENCHMARKS.md`, `docs/PS4_BitSerial_ZedRush_Final.pptx`, `reports/FINAL_REPORT.md`, and 14 structured `proofs/*` files. Verified all automated gates clean. |

## Currently Failing / Remaining
- **OOC timing-sim caveat:** `reports/sim/post_impl_timing_sim.log` logs **97 `$hold` warnings** on `RAMB18E1.v` inside `act_hid_mem_reg` (`340 ps` vs `405 ps` limit) despite `0` top-level X-states and full-SoC STA `WHS = +0.030 ns` (1-line lab-PC fix: `ram_style = "distributed"` on `act_hid_mem`).
- **Gitignored binaries:** `.bit`, `.xsa`, `.elf`, and `BOOT.BIN` are not committed in git and must be regenerated on the lab PC (`docs/RUN_ON_LAB_PC.md`).
- **Linux host baseline gaps (`d02db54`):** `app/test_end_to_end.py` failed on hardcoded Windows Verilator path; `tools/validate_imu_extractor.py` failed on missing cached raw UCI HAR file; Vivado/Vitis/`vercel` CLI absent locally (`docs/BASELINE.md`).

## Blocked (Hardware / External Only)
- On-board physical ZedBoard UART/HIL run (`reports/hil.json`, ARM global timer board speedup) — **pending** physical board connection via `docs/HARDWARE_BRINGUP.md` & `tools/hil_test.py`.
