# Proof 03 — Self-Checking Testbenches Before Bitstream

- **Individual Module Logs (`reports/sim/*.log` & `data/03_sim_results_table.csv`):**
  - **mod1_serializer_bram** (Icarus Verilog 12.0): `PASS` — `PASS: tb_mod1_serializer_bram (AXI-Stream stalls, TREADY backpressure, 8b/4b weights & planes)` (`reports/sim/mod1_serializer_bram.log`)
  - **mod2_pe_array** (Icarus Verilog 12.0): `PASS` — `PASS: tb_mod2_pe_array (16 PEs, 8b/4b signed & unsigned, +/-9.19M worst-case verified)` (`reports/sim/mod2_pe_array.log`)
  - **mod3_precision_ctrl** (Icarus Verilog 12.0): `PASS` — `PASS: tb_mod3_precision_ctrl (8b=19106 cyc, 4b=9874 cyc, speedup=1.935x)` (`reports/sim/mod3_precision_ctrl.log`)
  - **mod4_post_proc_argmax** (Icarus Verilog 12.0): `PASS` — `PASS: tb_mod4_post_proc_argmax (ReLU, shifts, saturation, 20 golden FC2 vectors, tie-break)` (`reports/sim/mod4_post_proc_argmax.log`)
  - **mod5_axi_demo_if** (Icarus Verilog 12.0): `PASS` — `PASS: tb_mod5_axi_demo_if (AXI4-Lite skews, 0-DSP flag, 4b/8b telemetry, LEDs)` (`reports/sim/mod5_axi_demo_if.log`)
  - **sys_vcd_1** (Icarus Verilog 12.0): `PASS` — `PASS: tb_ps4_system (N=1 | 8b acc=1/1 (100.00%) @ 19106 cyc | 4b acc=1/1 (100.00%) @ 9874 cyc | speedup=1.935x)` (`reports/sim/sys_vcd_1.log`)
  - **sys_iverilog_20** (Icarus Verilog 12.0): `PASS` — `PASS: tb_ps4_system (N=20 | 8b acc=20/20 (100.00%) @ 19106 cyc | 4b acc=20/20 (100.00%) @ 9874 cyc | speedup=1.935x)` (`reports/sim/sys_iverilog_20.log`)
  - **verilator_2947_full** (Verilator 5.055): `PASS` — `PASS: verilator_2947_full (N=2947 | 8b acc=2796/2947 (94.88%) @ 19106 cyc | 4b acc=2806/2947 (95.22%) @ 9874 cyc | speedup=1.935x | 0 mismatches)` (`reports/sim/verilator_2947_full.log`)
  - **xsim_20** (Vivado xsim): `PASS` — `PASS: tb_ps4_system (N=20 | 8b acc=20/20 (100.00%) @ 19106 cyc | 4b acc=20/20 (100.00%) @ 9874 cyc | speedup=1.935x)` (`reports/sim/xsim_20.log`)
  - **post_impl_timing_sim** (Vivado xsim (SDF)): `PASS` — `PASS: tb_post_impl_timing (checks=29030 | 0 X-states | 8b pred=4 @ 19106 cyc | 4b pred=4 @ 9874 cyc | SDF 100MHz clean)` (`reports/sim/post_impl_timing_sim.log`)
- **Backpressure & Stalls Verified:** Multi-cycle `TVALID=0` gaps while `TREADY=1`, `TREADY=0` byte-unpack backpressure, mid-flight `SW0` immunity, and skewed `AW/W` AXI4-Lite writes.
