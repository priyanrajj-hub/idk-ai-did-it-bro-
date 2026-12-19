# Run on the Lab PC (Regenerate Binaries & Capture Board Data)

**What is this file?** This lists the exact commands to run on the lab PC (where Vivado 2026.1, Vitis 2026.1, and the physical ZedBoard live) because `.bit`, `.xsa`, `.elf`, and `BOOT.BIN` are gitignored.

Abbreviations used here: **ELF** (Executable and Linkable Format ARM program), **XSA** (Xilinx Support Archive), **BOOT.BIN** (SD-card boot image), **HIL** (Hardware-in-the-Loop, live ZedBoard test), **SDF** (Standard Delay Format timing simulation file), **UART** (serial port `J14`), **DSP48E1** (hardware multiplier slice), **CLI** (Command-Line Interface).

## Why you need this file
Our `.gitignore` excludes large generated files (`*.bit`, `*.xsa`, `*.elf`, `BOOT.BIN`, `sw/build/`, `vivado/project/`, `golden/data/`).
So after cloning this repo onto the lab PC, follow these steps in order.

## Step 1: Pull latest code & check tools
```bash
git pull
python --version
```
Make sure Vivado 2026.1, Vitis 2026.1, and Python packages (`pytest`, `pyserial`, `numpy`) are installed.

## Step 2: Optional 1-line lab-PC RTL hardening before rebuilding
If you want to clear the `97 $hold` warnings in OOC SDF timing sim and tighten the AXI4-Lite/AXIS edge cases before regenerating the bitstream:
1. `rtl/bit_serial_serializer_bram.v` line 58: change `ram_style = "block"` -> `ram_style = "distributed"` for `act_hid_mem` (`64×8b`).
2. `rtl/axi_demo_if.v` lines 122 & 128: append `&& !s_axi_awready` (line 122) and `&& !s_axi_wready` (line 128).
3. `rtl/bit_serial_serializer_bram.v` line 113: clean up redundant `s_axis_tlast` condition and handle early `s_axis_tlast` if variable-length frames are needed.

*(If you skip Step 2, the current RTL still builds cleanly and matches all reports in `reports/`.)*

## Step 3: Regenerate Vivado build, firmware, and reports
```bash
python -u vivado/tcl/run_vivado_batch.py   # generates reports/ps4_system_wrapper.bit & .xsa + reports/*.rpt + summary.json + SDF sim
python -u sw/build_sw.py                   # generates sw/build/ps4_demo_app.elf & sw/build/BOOT.BIN
```
Or run the full pipeline via `Makefile` (`make impl`, `make fw`).

## Step 4: Deploy to ZedBoard & capture real HIL data
1. Connect `J17` (`PROG`), `J14` (`UART`), and `12V` power, with `JP7..JP11` set for JTAG (or copy `sw/build/BOOT.BIN` to microSD for SD boot).
2. Flash and start:
   ```bash
   python sw/deploy_zedboard.py
   ```
3. Run HIL test to write **`reports/hil.json`**:
   ```bash
   python tools/hil_test.py --list
   python tools/hil_test.py --port <COMx> --samples 50
   ```

## Step 5: Regenerate IMU validation (optional) & docs/site data
1. Download/restore raw UCI HAR data into `golden/data/UCI HAR Dataset/` if you want to re-run `python tools/validate_imu_extractor.py`.
2. Regenerate derived JSON/docs:
   ```bash
   python tools/gen_site_data.py
   python tools/gen_final_report.py
   ```
   *(And `python tools/gen_docs.py` if present to refresh `docs/08_RESULTS_AND_BENCHMARKS.md`.)*

## Step 6: Optional Vercel deploy
If the `vercel` CLI is logged in on the lab PC, deploy `judge_rag/` after verifying `node judge_rag/test_vercel_local.mjs` passes.
