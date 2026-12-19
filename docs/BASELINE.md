# Host Baseline Check (`docs/BASELINE.md`)

**What is this file?** This logs the exact baseline tests measured on this Linux host at commit `d02db54` before any fixes or doc edits were made.

Abbreviations used here: **CLI** (Command-Line Interface), **DSP48E1** (hardware multiplier slice), **LUT** (Look-Up Table), **FF** (Flip-Flop), **BRAM** (Block Random Access Memory), **UCI HAR** (University of California, Irvine Human Activity Recognition dataset), **IMU** (Inertial Measurement Unit), **HIL** (Hardware-in-the-Loop), **E2E** (End-to-End).

## Snapshot Metadata
- **Git commit (`HEAD`):** `d02db54`
- **Host OS:** Linux (no physical ZedBoard connected)
- **Tools missing locally:** `Vivado`, `Vitis`, `vercel` CLI (must run on lab PC / deploy host — see [RUN_ON_LAB_PC.md](RUN_ON_LAB_PC.md))

## Baseline Test Results (Measured on This Host)

| Check / Command | Status | Observed Output / Notes |
|---|---|---|
| `pytest golden/test_golden.py` | **PASS** | `4 / 4` passed (`W8A8`/`W4A4` accuracy, `26-bit` bounds, bit-exact match) |
| Icarus Verilog tests (`mod1..5` + `sys_vcd_1` + `sys_iverilog_20`) | **PASS** | `7 / 7` passed (`19,106` cyc 8b / `9,874` cyc 4b, `1.935x`, `0` mismatches) |
| Yosys `0.66` (`vivado/tcl/run_yosys_check.py`) | **PASS** | `ps4_bitserial_top`: `2,112` LUT, `805` FF, `9 RAMB36 + 11 RAMB18`, **`0` DSP48E1**, **`0` latch** (`reports/yosys_synth_summary.json`) |
| `tb/test_c_baseline.c` | **PASS** | `300 / 300` matched golden predictions in both modes |
| `tools/test_hil_protocol.py` | **PASS** | Mock UART `@JSON` protocol check passed |
| `node judge_rag/test_vercel_local.mjs` | **PASS** | `2,947 × 2` `/api/infer` check passed with **`0` mismatches** |
| `pytest app/test_end_to_end.py` | **FAIL** | Hardcoded Windows Verilator binary path in `app/server.py` (not found on this Linux host) |
| `python tools/validate_imu_extractor.py` | **FAIL** | Missing cached raw UCI HAR file `golden/data/UCI HAR Dataset/test/X_test.txt` (gitignored) |
| Vivado / Vitis / `vercel` CLI checks | **SKIPPED (missing)** | Not installed on this Linux host; run Vivado/Vitis on the lab PC ([RUN_ON_LAB_PC.md](RUN_ON_LAB_PC.md)) |

## Key Takeaway
Every core math, RTL simulation, Yosys `0-DSP` check, C baseline, mock HIL protocol, and Vercel `2,947 × 2` parity check passes cleanly on Linux. The only two baseline failures are environment-specific (hardcoded Verilator path and missing gitignored raw UCI HAR dataset file).
