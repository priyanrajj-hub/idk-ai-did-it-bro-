# Baseline Verification Record (`docs/BASELINE.md` — Tag `v1-verified`)

**Recorded:** `2026-12-19` on branch `main` prior to `v2-upgrade` RTL enhancements.  
**Target Device:** Digilent ZedBoard (`xc7z020clg484-1` @ `100 MHz` PL clock)  
**Verified By:** Full `make all` pipeline (`golden` + `synth` + `sim` + `impl` + `fw` + `site-data` + `test-site` + `report`).

---

## 1. Golden Model & Verification Gate Results

| Check / Target | Measured Outcome | Evidence File |
|---|---|---|
| `make golden` (`UCI HAR 561 -> 64 -> 6`) | **PASS (`4/4` pytest)** — Float32 `94.67%`, W8A8 `94.88%`, W4A4 `95.22%`, `26-bit` acc proof, `0` int64 mismatches | `golden/results.json` |
| `make synth` (`Yosys 0.71 synth_xilinx`) | **PASS** — `ps4_bitserial_top`: `2,014` LUTs, `805` FFs, `9` RAMB36 + `11` RAMB18, **`0` DSP48E1**, **`0` Latches** | `reports/yosys_synth_summary.json` |
| `make sim` (`mod1..5`, `sys_vcd_1`, `iverilog_20`, `xsim_20`, `verilator_2947_full`) | **PASS** — All 5 unit TBs (with `TVALID`/`TREADY` stalls & skewed AXI-Lite) + `2,947 x 2 = 5,894` Verilator inferences (`0` mismatches) | `reports/sim_results.json`, `reports/sim/*.log` |
| End-to-End PL Latency (`first AXIS beat -> done_pulse`) | **8-bit (`W8A8`): `19,106` cycles (`191.06 us`)**; **4-bit (`W4A4`): `9,874` cycles (`98.74 us`)** -> **`1.935x`** E2E reduction (`18,544`/`9,312` compute+post only) | `reports/summary.json`, `golden/results.json` |

---

## 2. Vivado 2026.1 Post-Implementation & Timing Simulation Baseline

| Metric | Measured Value | Hard Gate | Evidence |
|---|---|---|---|
| **DSP48E1 Slices** | **`0 / 220` (`0.00%`)** | `== 0` (**PASS**) | `reports/utilization.rpt` |
| **Inferred Latches** | **`0` (`0` warnings)** | `== 0` (**PASS**) | `reports/summary.json` |
| **Timing (`100 MHz`)** | **`WNS = +1.413 ns`**, `TNS = 0.0 ns`, `WHS = +0.030 ns`, **`Fmax = 116.46 MHz`** | `WNS >= 0, TNS == 0` (**PASS**) | `reports/timing_summary.rpt` |
| **Slice LUTs / FFs / BRAM36** | `2,879 / 53,200 (5.41%)` LUT, `2,701 / 106,400 (2.54%)` FF, `24.5 / 140 (17.50%)` BRAM | Fits `XC7Z020` (**PASS**) | `reports/utilization.rpt` |
| **Critical Warnings / DRC Errors** | Synth `0`, Impl `0`, DRC Errors `0` | `== 0` (**PASS**) | `reports/drc.rpt`, `reports/methodology.rpt` |
| **Power Breakdown** | Total `1.757 W` (`PS7 = 1.539 W`, **PL-only Dynamic = `0.071 W`**, Static = `0.147 W`) | Measured | `reports/power.rpt` |
| **OOC 16-PE vs. MAC Baseline** | Bit-Serial PE16: `578` LUT / `0` DSP / `0.007 W` vs LUT-MAC: `1,537` LUT (`2.66x`) / `0.021 W` (`3.0x`) vs DSP-MAC: `16` DSP48 | Verified | `reports/ooc_*` |
| **Routed Post-Impl SDF Timing Sim** | **`PASS`** (`29,030` checks, **`0` X-states**, `19,106` / `9,874` cycles clean) | `0` X-states (**PASS**) | `reports/sim/post_impl_timing_sim.log` |

---

## 3. Firmware, Studio, Website & On-Board Status Baseline

- **PS Firmware (`make fw`):** Built with Vitis 2026.1 (`-O2`): `sw/build/ps4_demo_app.elf` (`669,564` bytes) and `sw/build/BOOT.BIN` (`4,639,068` bytes).
- **Web & Studio (`make site-data test-site`):** `pytest app/test_end_to_end.py` (`1 passed`), `judge_rag/test_vercel_local.mjs` (`2,947 x 2` `/api/infer` `0` mismatches + Chromium UI/WebSerial/IMU/Mobile `390px` `PASS`).
- **Physical Board HIL (`reports/hil.json`):** **`PENDING-ON-BOARD`** — awaiting physical ZedBoard JTAG/UART execution (`python sw/deploy_zedboard.py` + `python tools/hil_test.py`).
