# Running Vivado 2026.1 & Hardware Builds on the Lab PC

> **What is this file?** Exact reproducible commands for running synthesis, implementation, bitstream generation, Out-of-Context (OOC) comparisons, and Vitis bare-metal firmware builds on a Lab Windows/Linux workstation with Vivado 2026.1 and Vitis 2026.1 installed.

## 1. Prerequisites
- Xilinx/AMD **Vivado 2026.1** and **Vitis 2026.1** (paths configured in `vivado/tcl/run_vivado_batch.py` and `sw/build_sw.py`).
- Python 3.10+ with `numpy`, `pytest`, `pyserial`, `python-pptx`.

## 2. Full Vivado Batch Flow (`01` -> `06` + Bitstream + `.xsa`)
```powershell
# From repository root:
python vivado/tcl/run_vivado_batch.py
```
This runs:
1. `vivado/tcl/package_ip.tcl` — packages `ps4_bitserial_top` (`rtl/*.v`) as IP with AXI4-Stream + AXI4-Lite.
2. `vivado/tcl/build_bd_and_impl.tcl` — builds `ps4_system` (`ps7_0` @ `100 MHz`, `axi_dma_0`, `axi_gpio_0`, `ps4_core_0`), applies `vivado/xdc/zedboard_ps4.xdc`, runs synthesis + implementation + `write_bitstream`, exports `reports/ps4_system_wrapper.bit` & `reports/ps4_system_wrapper.xsa`, and fails non-zero if `DSP48 != 0`, `WNS < 0`, `TNS != 0`, or `latches != 0`.
3. `vivado/tcl/compare_mac_vivado.tcl` — OOC synthesis/impl for `bitserial_pe16`, `mac_lut16`, and `mac_dsp16`.
4. `python3 tools/gen_reports_summary.py` — validates all hard gates and writes `reports/summary.json` + `reports/mac_vs_bitserial.json`.

## 3. Standalone Zero-DSP Check (Linux/WSL without Opening Vivado GUI)
```bash
python3 vivado/tcl/run_yosys_check.py
```

## 4. Vitis Bare-Metal Firmware (`sw/build/ps4_demo_app.elf` & `BOOT.BIN`)
```bash
python3 sw/build_sw.py
```
Stage output: `sw/build/ps4_demo_app.elf` (`-O2` compiled with Cortex-A9 Global Timer fix) and `sw/build/BOOT.BIN` ready for SD card or JTAG download.
