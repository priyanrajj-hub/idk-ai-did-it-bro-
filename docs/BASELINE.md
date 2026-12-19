# Step 0 Baseline Record

- **Date:** 2026-12-19 17:28 IST
- **Target Device:** Digilent ZedBoard (`xc7z020clg484-1`) @ 100 MHz PL clock
- **Repo Commit:** `0be289c`

## Installed Tools Detected
- **Vivado 2026.1:** `E:\2026.1\Vivado\bin\vivado.bat` (available on Windows host via WSL interop)
- **Vitis / XSDB 2026.1:** `E:\2026.1\Vitis\bin\xsdb.bat`, `bootgen.bat`, `vitis.bat`
- **Icarus Verilog:** `/usr/bin/iverilog` (12.0)
- **Verilator / Yosys:** `oss-cad-suite` (`verilator_bin.exe`, `yosys.exe` v0.71)
- **Python 3.10.12 (WSL):** `numpy 1.21.5`, `scipy 1.8.0`, `pytest 6.2.5`, `pyserial`
- **Node / Vercel CLI:** Node `v22.23.5`, Vercel CLI `68.6.0` (Linux) & `59.11.7` (Windows)

## Initial Baseline Gate Check (`0be289c`)
- `python3 -m pytest golden/test_golden.py app/test_end_to_end.py`: **5 passed** (`2.97s`)
- `python3 tb/run_sims.py --tool iverilog --samples 5`: **PASS** (`5/5` unit TBs + system TB, `0` mismatches)
- Existing Vivado post-impl reports (`reports/vivado_metrics.json`): `DSP48 = 0/220`, `LUT = 2883 (5.42%)`, `FF = 2708 (2.55%)`, `BRAM36 = 24 (17.14%)`, `WNS = +0.439 ns`, `Fmax = 104.59 MHz`
- Existing bitstream & ELF: `reports/ps4_system_wrapper.bit` (`4,045,773` B), `sw/build/ps4_demo_app.elf` (`662,648` B), `sw/build/BOOT.BIN` (`4,639,068` B)
- Gaps to close cleanly:
  1. Standardized machine-readable `reports/summary.json`, `reports/sim/summary.json`, `reports/mac_vs_bitserial.json`, `reports/hil.json`, and `public/data/metrics.json` (`0` hard-coded UI metrics).
  2. Cycle-count reconciliation doc (`docs/CYCLE_COUNT.md`: `18,544` vs `9,312` vs `18,291` mid-run snapshot) + post-impl X-output diagnosis note.
  3. Modular C firmware files (`dma.c`, `regs.c`, `arm_baseline.c`, `uart_json.c`) + `docs/PROTOCOL.md` + `tools/hil_test.py --mock` + `docs/10_HARDWARE_BRINGUP.md`.
  4. Fix Android/Brave `"Motion permission denied"` on Phone Live IMU (`Generic Sensor API` fallback + Brave site-settings prompt + bundled sample IMU + explicit software-demo label) + 6-tab simple-English UI (`How It Works` 3x11=33 stepper, `Live Demo`, `Hardware` WebSerial + Mock Serial, `Results`, `Glossary`, grounded `Judge Q&A`) + local `vercel build`.
  5. Reorganized simple-English docs (`docs/00_START_HERE.md` .. `10_HARDWARE_BRINGUP.md`), `tools/gen_docs.py`, `reports/FINAL_REPORT.md`, `Makefile` (`all`, `report`, `hil-mock`, `site-data`, `test-site`), updated 7-slide deck.
