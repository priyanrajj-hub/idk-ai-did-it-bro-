HISTORICAL: superseded; all items below were resolved. See reports/FINAL_REPORT.md.

# Phase A Adversarial Audit & Cycle-Count Reconciliation

**Audit Date:** 2026-12-19 15:38 IST (`git HEAD`: `0be289c`)  
**Auditor Role:** Senior FPGA / Full-Stack QA Lead  
**Rule:** Zero trust on prior claims; every score/status below comes strictly from direct adversarial re-runs and file inspections in this workspace.

---

## 1. Adversarial Audit Table (Claim vs. Re-Run Result)

| Claim / Area | Source File(s) | Adversarial Re-Run / Inspection Method & Output | Verdict |
|---|---|---|---|
| **Golden Model & Vector Accuracy** (`float=94.67%`, `w8a8=94.88% >= 92%`, `w4a4=95.22%`, 26b proof) | `golden/results.json`, `golden/test_golden.py`, `golden/bitserial_ref.py` | Executed `pytest -v golden/test_golden.py` -> **4 passed in 1.73s** (`acc1/acc2` bounds + bit-exact `int64` match + thresholds verified). Cycle constants in `results.json` (`18544`/`9312`) only count compute+post, not `first AXIS beat -> done_pulse`. | **PARTIAL / RECONCILE** |
| **Unit TBs + Full 2,947 x 2 System Sim** (`mod1..5`, `iverilog`, `verilator`, `xsim`) | `tb/run_sims.py`, `rtl/*.v`, `reports/sim_results.json` | Executed `python tb/run_sims.py --tool all --samples 20` -> **exit 0** (`mod1..5`, `sys_vcd_1`, `sys_iverilog_20`, `verilator_2947_full` `0 mismatches`, `xsim_20`). Gaps: no per-module logs saved in `reports/sim/`, and `cycle_count` excludes AXI-Stream RX load. | **PASS (with Phase B logging/cycle fix)** |
| **Yosys `synth_xilinx` DSP=0 & Latch=0 Check** | `vivado/tcl/run_yosys_check.py` | Executed `python vivado/tcl/run_yosys_check.py` -> **`RuntimeError: Yosys failed (exit 3221225785)`**. Bug: `oss-cad-suite\bin` was on system `PATH` without `oss-cad-suite\lib`, causing `if YOSYS_EXE.exists() and not native_ys:` to skip adding `lib` to `PATH`. Calling `environment.bat && yosys -V` exited `0`. | **FAIL** |
| **Vivado Impl, Gates, Reports & Timing Sim** (`0/220 DSP`, `WNS +0.439 ns`, no X outputs) | `vivado/tcl/build_bd_and_impl.tcl`, `reports/vivado_*` | `reports/vivado_*` were generated at `11:53-12:09` (before `069b199` touched `build_bd_and_impl.tcl` at `14:24`). Missing `reports/summary.json`, `drc.rpt`, `methodology.rpt`; TCL did not fail on `TNS != 0` or critical warnings; no scripted post-impl timing simulation (`write_verilog -mode timesim`) — earlier unstimulated `ps4_system_wrapper` GUI run showed `XXXX`. | **FAIL (stale / missing reports & timing sim)** |
| **PS Firmware & SD Boot Image (`BOOT.BIN`)** | `sw/main.c`, `sw/build_sw.py`, `app/test_end_to_end.py` | Executed `pytest -v app/test_end_to_end.py` -> **FAILED** at line 72 (`boot_bin_exists == False`). `sw/main.c` was updated at `14:24`, while `sw/build/ps4_demo_app.elf` is stale (`12:14`) and `BOOT.BIN` is missing. UART CLI lacks unified JSON commands (`infer idx`, `infer features`, `set mode`, `sweep`, `regs`). Also `tools/hil_test.py` and `docs/PROTOCOL.md` do not exist yet. | **FAIL** |
| **Local Studio E2E Test Suite** | `app/test_end_to_end.py`, `app/server.py`, `app/public/index.html` | Failed on missing `BOOT.BIN`. Also `app/public/index.html` (`9312`/`18544`) and `app/server.py` (`18544`/`9312`) contain hardcoded cycle constants. | **FAIL** |
| **Vercel Harness (`test_vercel_local.mjs`)** | `judge_rag/test_vercel_local.mjs` | Executed `node judge_rag/test_vercel_local.mjs` -> **FAILED (exit 1)**: `Error: Cannot find module 'playwright'` in Windows Node (Playwright lives under WSL `/home/priyanrajj/.local/lib/node_modules/playwright`) and catch check used `"Cannot find package"`. | **FAIL** |
| **Zero Hardcoded Metrics / Single Source of Truth (`metrics.json`)** | `judge_rag/public/index.html`, `judge_rag/lib/ps4_engine.mjs`, `judge_rag/api/ask.mjs` | Static inspection & `Select-String` found hardcoded strings across HTML/JS/RAG prompts (`0/220 DSP48E1 · WNS +0.439 ns`, `18,544 cyc`, `9,312 cyc`, `185.44 us`, `93.12 us`, `1.991x`, `2.66x`, `3.0x`, static `"HW == SW Bit-Exact (0 Mismatch)"` badge). No `tools/gen_site_data.py` or `public/data/metrics.json`. | **FAIL** |
| **Live Hand IMU Permission, Fallback & Calibration** | `judge_rag/public/index.html` (`toggleLiveHandSensor`), `judge_rag/lib/ps4_engine.mjs` | Inspection found: only checks `DeviceMotionEvent.requestPermission`, shows bare `alert('Motion permission denied.')`, no `window.isSecureContext` / `DeviceOrientationEvent` / Generic Sensor API fallback / Brave instructions / bundled IMU fallback / `"software-side demo input"` label, and no automated `128x6 -> 561` error check against UCI HAR samples. | **FAIL** |
| **WebSerial Connect / Disconnect / Errors & Judge RAG Guardrails** | `judge_rag/public/index.html`, `judge_rag/api/ask.mjs` | Inspection found: no disconnect UI button or clean error differentiation (no-port vs permission denied vs unplug), no mock-serial test, and `api/ask.mjs` embeds hardcoded numbers instead of strictly citing `metrics.json` & refusing unmeasured values. | **FAIL** |

---

## 2. Cycle-Count Reconciliation (`18,544` vs `9,312` vs `xsim 18,291` vs AXIS-to-Done)

### Why `cycle_count = 18291` appeared in Vivado `xsim`
In `rtl/precision_ctrl_fsm.v` (`v1`), `cycle_count` increments live every clock while `busy == 1` (`done_pulse == 0`) and freezes upon entering `ST_DONE`:
- At the end of a full 8-bit inference (`done_pulse == 1`), `cycle_count` reaches `18,544` (`5` prefetch + `2,308 * 8 = 18,464` compute + `70` FC2 post + `5` drain = `18,544`).
- Placing the Vivado waveform cursor mid-inference before `done_pulse` (inside FC2 compute) reads an intermediate running count — e.g., **`18291`** (`~253` cycles before `done_pulse`, in 8-bit FC2) or **`2995`** (at `1.374520 ms` during FC1 in the saved screenshot) — whereas reading after `done_pulse` shows the latched final count (`18,544` / `9,312`).

### Definition Mismatch Fixed in Phases B–F
Previously, `precision_ctrl_fsm` reset `cycle_count` to `0` at `rx_done` (after AXI-Stream RX finished), excluding input frame streaming time (`141` x 32-bit beats = `561` zero-stall RX unpack cycles + `1` handshake cycle = **`562` cycles**).

Per Phase A Requirement #3, **inference cycles** is standardized across **RTL, testbenches, bare-metal firmware, golden model, `reports/summary.json`, and both web apps** as:
> **Exact PL clock cycles (`@ 100 MHz`) from the first accepted AXI4-Stream beat (`s_axis_tvalid && s_axis_tready` for feature `0`) to `done_pulse`:**
$$\text{Total Inference Cycles (zero-stall AXIS)} = \underbrace{562}_{\text{AXIS RX (141 beats) + FSM handover}} + \underbrace{5}_{\text{prefetch}} + \underbrace{\left(\left\lceil\frac{64}{16}\right\rceil \cdot 561 + \left\lceil\frac{6}{16}\right\rceil \cdot 64\right)\cdot B}_{2,308 \cdot B\text{ compute}} + \underbrace{75}_{\text{FC2 post + drain}}$$
- **8-bit Mode (`SW0 = 1, B = 8`, zero-stall AXIS):** `562 + 18,544 = 19,106 cycles` (`191.06 us` @ 100 MHz)
- **4-bit Mode (`SW0 = 0, B = 4`, zero-stall AXIS):** `562 + 9,312 = 9,874 cycles` (`98.74 us` @ 100 MHz)
- **Speedup Ratio (`8b / 4b`):** `19,106 / 9,874 = 1.935x` (~2x end-to-end incl. shared 562-cycle AXI-Stream RX; pure compute `18,464 / 9,232 = 2.000x`, compute+post `18,544 / 9,312 = 1.991x`).
- When AXI-Stream `TVALID` stalls are injected mid-frame (`inject_stalls=1` for `S` stall cycles after beat 0), hardware `CYCLE_COUNT` (`0x0C`) naturally measures `19,106 + S` (exact match to wall-clock `first_axis_beat -> done_pulse`).

---

## 3. Remediation Order (Executing Immediately)
1. **Phase B (RTL + Full Verification):** Unify `cycle_count` (`first AXIS beat -> done_pulse`), latch mode at inference start, add per-module logs under `reports/sim/`, keep `TVALID`/backpressure stall checks + full 2,947x2 verification.
2. **Phase C (Vivado + Yosys + Post-Impl Timing Sim):** Fix `run_yosys_check.py` Windows `lib` PATH bug, enforce strict Vivado hard gates (`DSP=0`, `LATCH=0`, `WNS>=0`, `TNS=0`, no critical warnings), generate `reports/{utilization,timing_summary,power,drc,methodology}.rpt` + `reports/summary.json`, and run clean post-implementation timing simulation (`write_verilog -mode timesim` with real stimulus + `glbl` -> zero `X`s).
3. **Phase E (Items 1–3 & 4–7):** Build `tools/gen_site_data.py` -> `public/data/metrics.json`, remove all hardcoded metrics, add 2,947x2 `/api/infer` automated check + dynamic `HW == SW` badge, fix Live Hand IMU + sample calibration test, harden WebSerial + mock test, enforce RAG citations, fix Playwright/DOM tests, verify `vercel build` locally.
4. **Phase D + F (Firmware + HIL + One-Command Proof + Separate Proof Files):** Align `sw/main.c` UART J14 JSON protocol & rebuild `.elf` + `BOOT.BIN`, write `docs/PROTOCOL.md`, `tools/hil_test.py`, complete `Makefile`, `reports/FINAL_REPORT.md`, `docs/HARDWARE_BRINGUP.md`, structured `proofs/` directory, and updated Review 3 PPT.
