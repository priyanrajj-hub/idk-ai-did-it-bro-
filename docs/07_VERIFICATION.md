# Verification & Testbench Results — PS 4

> **What is this file?** How every hardware module and software reference is tested bit-by-bit before bitstream generation, along with the latest verified pass/fail results.

---

## 1. Verification-First Methodology

Under Mandatory Rule 2 (`Zed_Rush_Problem_Statements.pdf`), every **PL** (`Programmable Logic`) **RTL** (`Register-Transfer Level`) module is verified with self-checking **testbenches** against our Python **golden model** (`golden/bitserial_ref.py`) before running on the **FPGA** (`Field-Programmable Gate Array`).

1. **Golden Reference & Quantization Gate (`golden/test_golden.py`):**
   Asserts **W8A8** (`8-bit Weights, 8-bit Activations`) accuracy `>= 90%` (`94.88%` achieved, passing the `>= 92%` bar), checks `26-bit` signed accumulator bounds, and proves bit-for-bit equality between the Python bit-serial shift-and-add loop and integer `int64` matrix math (`4/4` tests passed in `pytest`).
2. **Per-Module Unit Testbenches (`tb/tb_mod1..5` via Icarus Verilog `12.0`):**
   - `tb/tb_mod1_serializer_bram.v`: Streams `561` bytes over `141` **AXI4-Stream** (`Advanced eXtensible Interface 4 Stream`) beats, injects deterministic `TVALID` (`Transfer Valid`) stalls every 3rd beat, verifies `TREADY` (`Transfer Ready`) backpressure during 32-to-8-bit unpacking, checks all 4 FC1 weight tiles (`8b`) and hidden RAM write/read (`4b`).
   - `tb/tb_mod2_pe_array.v`: Verifies all `16` **PEs** (`Processing Elements`) across 8-bit signed (`561` inputs), 8-bit unsigned (`64`), 4-bit signed (`64`), 4-bit unsigned (`64`), and worst-case `+/-9.19M` stress (`x = -128`, `w = -128 / +127` for `561` cycles).
   - `tb/tb_mod3_precision_ctrl.v`: Verifies slide switch **`SW0`** (`Slide Switch 0`) mode latching (`8b = 18,544` cycles, `4b = 9,312` cycles, `1.991x` speedup), **AXI4-Lite** override + `rerun_pulse`, exact `pe_en` count (`2,308 * B`), and confirms `sign_plane` never asserts during unsigned FC2.
   - `tb/tb_mod4_post_proc_argmax.v`: Verifies FC1 **ReLU** (`Rectified Linear Unit`) + saturation corners (`-50000->0`, `2000000->255`, `-100->0`, `100000->15`), `20` golden FC2 logit vectors (`10` in 8b + `10` in 4b), and explicit tie-breaking (`class 1 == class 4 == +7` -> `class 1` wins).
   - `tb/tb_mod5_axi_demo_if.v`: Tests all 3 AXI4-Lite write timing skews (`simultaneous`, `AW-before-W`, `W-before-AW`), magic ID `0x5053`, `STATUS[4] = 1` (`0-DSP48` flag), accuracy counters, `CYCLE_4B_LAST` (`9,312`) / `CYCLE_8B_LAST` (`18,544`), counter clear, and **LED** (`Light-Emitting Diode`) outputs `LD[7:0]`.
3. **Full-System RTL Testbenches (`tb/tb_ps4_system.v` & `tb/verilator_main.cpp`):**
   - **Icarus Verilog & Vivado `xsim` (`tb_ps4_system.v`):** Tests full `ps4_bitserial_top` on `N = 20` vectors in both `8b` and `4b` modes with AXI4-Stream `TVALID` stalls, bit-exact hidden layer `act_hid_mem` checks, AXI4-Lite reads, and `LD[7:0]` checks (`0` mismatches). Also generates `docs/waveforms/ps4_system_demo.vcd` (`N = 1`).
   - **Verilator `5.055` (`tb/verilator_main.cpp`):** Compiles `ps4_bitserial_top` to native C++ and tests **all `2,947` UCI HAR test vectors in BOTH `8-bit` and `4-bit` modes** (`5,894` total hardware inferences) with `TVALID` stalls on the first 30 vectors.
4. **Host C Fixed-Point Baseline (`tb/test_c_baseline.c`) & Structural DSP=0 Checks:**
   - Host `gcc -O2` C test verifies `arm_baseline_infer` matches golden predictions and first 10 FC2 accumulators on `300` vectors (`0` mismatches).
   - Yosys `synth_xilinx` (`vivado/tcl/run_yosys_check.py`) and Vivado post-synth/post-impl gates enforce `DSP48E1 == 0` and `LATCH == 0`.

---

## 2. Latest Verified Pass/Fail Results (`reports/sim_results.json` & `reports/dsp_check.txt`)

| Verification Suite | Tool / Target | Coverage | Measured Result | Runtime | Status |
|---|---|---|---|---:|---|
| `golden/test_golden.py` | Python `pytest` | Thresholds, `26b` bounds, `256x2` vectors, `.mem`/`.coe`/`model_data.h` | `4/4` checks passed (`0` errors) | `0.63 s` | **PASS** |
| `mod1_serializer_bram` | Icarus Verilog `12.0` | `141` beats, `TVALID` stalls, `TREADY` backpressure, 8b/4b | `0` errors | `0.38 s` | **PASS** |
| `mod2_pe_array` | Icarus Verilog `12.0` | `16` PEs, 8b/4b signed & unsigned, `+/-9.19M` stress | `0` errors | `0.59 s` | **PASS** |
| `mod3_precision_ctrl` | Icarus Verilog `12.0` | `SW0` `8b=18,544` vs `4b=9,312` (`1.991x`), override, `sign_plane` | `0` errors | `0.15 s` | **PASS** |
| `mod4_post_proc_argmax` | Icarus Verilog `12.0` | ReLU/sat corners, `20` FC2 vectors, tie-break | `0` errors | `0.01 s` | **PASS** |
| `mod5_axi_demo_if` | Icarus Verilog `12.0` | AXI4-Lite skews, `0x5053`, `0-DSP48` flag, `4b/8b` regs, LEDs | `0` errors | `0.01 s` | **PASS** |
| `sys_vcd_1` | Icarus Verilog `12.0` | `N=1` both modes + VCD waveform dump (`ps4_system_demo.vcd`) | `8b=1/1`, `4b=1/1` (`18,544` vs `9,312`) | `1.70 s` | **PASS** |
| `sys_iverilog_20` | Icarus Verilog `12.0` | `N=20` both modes + hidden RAM checks + `TVALID` stalls | `8b=20/20`, `4b=20/20` (`0` mismatches) | `24.41 s` | **PASS** |
| `xsim_20` | Vivado `xsim` `2026.1` | `N=20` both modes in Xilinx simulator | `8b=20/20`, `4b=20/20` (`0` mismatches) | `19.03 s` | **PASS** |
| `verilator_2947_full` | Verilator `5.055` | **All `2,947` vectors x 2 modes** (`5,894` inferences) | `8b=2,796/2,947 (94.88%)`, `4b=2,806/2,947 (95.22%)`, **`0` mismatches** | `7.59 s` sim | **PASS** |
| `tb/test_c_baseline.c` | `gcc -O2` host C | `N=300` embedded vectors in `sw/model_data.h` | `8b=295/300`, `4b=293/300` (`0` mismatches vs golden) | `< 0.1 s` | **PASS** |
| Yosys + Vivado Gate | Yosys `0.71` & Vivado `2026.1` | Structural `DSP48E1 == 0`, `LATCH == 0`, `WNS >= 0 ns` | `0 / 220` DSP48E1, `0` latches, `WNS = +0.439 ns` | — | **PASS** |
| Physical ZedBoard Live Run | Digilent ZedBoard (`J14` **UART** / `J17` **JTAG**) | On-board **ARM** (`Advanced RISC Machine`) vs **PL** latency | `pending` (awaiting lab ZedBoard USB-UART capture) | — | **PENDING-ON-BOARD** |

*Detailed generated metrics and source JSON timestamps live in [docs/08_RESULTS_AND_BENCHMARKS.md](08_RESULTS_AND_BENCHMARKS.md).*
