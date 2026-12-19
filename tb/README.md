**What is this file?** This guide describes every testbench in `tb/`, what a `PASS` result proves, and how to run each simulator.

# Verification Testbenches (`tb/`)

The `tb/` folder holds unit tests, full-system RTL (Register-Transfer Level) simulations, a C baseline self-check, a post-implementation timing bench, and dataset scripts. `tb/run_sims.py` orchestrates Icarus Verilog, Verilator, and Vivado `xsim`.

## Testbench Guide

| File | Scope | What `PASS` Means |
|---|---|---|
| `tb/tb_mod1_serializer_bram.v` | Module 1 (`bit_serial_serializer_bram.v`) | AXI4-Stream (Advanced eXtensible Interface 4 Stream) byte unpacking, `TVALID`/`TREADY` backpressure stalls, 8-bit and 4-bit weight reads, and LSB-first (Least Significant Bit) bit-plane slicing all match expected values. |
| `tb/tb_mod2_pe_array.v` | Module 2 (`bit_serial_pe_array.v`) | All `16` PEs (Processing Elements) match exact 8-bit/4-bit signed and unsigned bit-serial math, including worst-case `+/-9.19M` 26-bit accumulator swings with zero overflow. |
| `tb/tb_mod3_precision_ctrl.v` | Module 3 (`precision_ctrl_fsm.v`) | FSM (Finite-State Machine) transitions, `SW0` synchronization, mid-flight mode latching, and zero-stall latencies (`19,106` cycles in 8-bit, `9,874` cycles in 4-bit, `1.935x` ratio) pass. |
| `tb/tb_mod4_post_proc_argmax.v` | Module 4 (`post_proc_argmax.v`) | Bias add, ReLU (Rectified Linear Unit), arithmetic right shifts, saturation bounds, `20` golden FC2 vectors, and deterministic ArgMax tie-breaking (lowest index wins) all match. |
| `tb/tb_mod5_axi_demo_if.v` | Module 5 (`axi_demo_if.v`) | AXI4-Lite skewed `AW`/`W` writes, register readback, magic `0x5053`, zero-DSP flag bit, cycle latches, and LED (Light-Emitting Diode) outputs pass. |
| `tb/tb_ps4_system.v` | Full RTL (`ps4_bitserial_top.v`) | End-to-end streaming inference against `golden/vectors/` in both 8-bit and 4-bit modes. Confirms bit-exact class predictions, `19,106` / `9,874` cycles, and `1.935x` speedup. Optionally dumps a 1-sample VCD (Value Change Dump) to `docs/waveforms/ps4_system_demo.vcd`. |
| `tb/verilator_main.cpp` | Full 2,947 × 2 RTL (`ps4_bitserial_top.v`) | Compiles RTL to native C++ via Verilator. Runs all `2,947` UCI HAR test vectors in BOTH 8-bit (`W8A8`) and 4-bit (`W4A4`) modes (`5,894` inferences total). `PASS` requires `0` mismatches vs. golden predictions and exact cycle counts (`19,106` / `9,874`). |
| `tb/tb_post_impl_timing.v` | Post-Impl Netlist + SDF (Standard Delay Format) | Holds `rst_n` low past the `100 ns` Xilinx `glbl.GSR` pulse, then runs 8-bit and 4-bit inference under routed `100 MHz` timing delays. `PASS` requires zero `X`/`Z` states and exact predictions at `19,106` / `9,874` cycles. |
| `tb/test_c_baseline.c` | Host C Reference (`sw/model_data.h`) | Compiles and checks the exact fixed-point integer C algorithm used by `sw/main.c` against all `300` embedded vectors in both modes and the first `10` FC2 accumulators. |
| `tb/live_test_real_dataset.py` | End-to-End Dataset Check | Feeds real raw float rows from `golden/data/UCI HAR Dataset/test/` (when present) into the local Studio server (`app/server.py`) and optional deployed app, verifying `0` RTL/C/golden mismatches. |
| `tb/run_sims.py` | Runner Script | Cross-platform runner (auto-detects native Linux/macOS Verilator via `verilator --getenv VERILATOR_ROOT`, with Windows/WSL fallback). Writes logs to `reports/sim/` and updates `reports/sim_results.json` while preserving prior tool entries on single-tool runs. |

## How to Run

### 1. Icarus Verilog (Unit TBs + 1-sample VCD + 20-sample System TB)
```bash
python3 -u tb/run_sims.py --tool iverilog --samples 20
```
Logs: `reports/sim/mod1_serializer_bram.log` .. `mod5_axi_demo_if.log`, `sys_vcd_1.log`, `sys_iverilog_20.log`.

### 2. Verilator (All 2,947 × 2 = 5,894 Inferences)
```bash
python3 -u tb/run_sims.py --tool verilator
```
Log: `reports/sim/verilator_2947_full.log`.

### 3. Vivado `xsim` (20-sample System TB, Requires Vivado)
```bash
python3 -u tb/run_sims.py --tool xsim
```
Log: `reports/sim/xsim_20.log`. If Vivado is not installed locally, `run_sims.py` prints a skip message and preserves existing `xsim_20` results when run with `--tool verilator` or `--tool iverilog`.

### 4. All Simulators Together
```bash
python3 -u tb/run_sims.py --tool all --samples 20
```

### 5. Standalone C Baseline Self-Check
```bash
gcc -O2 -Wall -Wextra tb/test_c_baseline.c -o tb/build/test_c_baseline && ./tb/build/test_c_baseline
```
