# 13 · How to Reproduce Everything & Download Release Binaries

---

## 1. Ready-to-Flash Release Files (`release/`)

| File | Purpose | How to Load on ZedBoard |
|---|---|---|
| [`release/BOOT.BIN`](../../release/BOOT.BIN) | Complete microSD boot image (`fsbl.elf` + `.bit` + `ps4_demo_app.elf` w/ calibrated `PS4_GTIMER_HZ` fix) | Copy to FAT32 SD card root, set `JP7..JP11` to SD boot (`MIO4/5=3V3`, `MIO2/3/6=GND`), power ON |
| [`release/ps4_system_wrapper.bit`](../../release/ps4_system_wrapper.bit) | Routed `xc7z020clg484-1` FPGA bitstream (`0` DSP48, `WNS +1.413 ns`) | Program over `J17 PROG` via Vivado Hardware Manager or `sw/deploy_zedboard.py` |
| [`release/ps4_system_wrapper.xsa`](../../release/ps4_system_wrapper.xsa) | Vivado 2026.1 hardware handoff archive (PS7 + AXI-DMA + GPIO + custom IP) | Input to Vitis `sw/build_sw.py` |
| [`release/ps4_demo_app.elf`](../../release/ps4_demo_app.elf) | Bare-metal ARM Cortex-A9 `-O2` firmware executable | Run via `xsdb` / Vitis over `J17 PROG` |
| [`release/SHA256SUMS.txt`](../../release/SHA256SUMS.txt) | SHA-256 checksums for all 4 binaries | Verify integrity after download |

### Current [`release/SHA256SUMS.txt`](../../release/SHA256SUMS.txt)
```text
9488b149aff4c501859b061b60d7404c45feca0de16f1b2eb4f4ecb2702722e6  ps4_system_wrapper.bit
c07633dad343794769a07da7b8cfad70214728a0b3942ad1f865e88332c7fc79  ps4_system_wrapper.xsa
f157951d56e6f6908bc3a1f97492c33e682c7498f81b102453c088868c49e966  ps4_demo_app.elf
129ababfbcb10cf40e7410daf54baff46706e31ab3edc698daa37068a1567b07  BOOT.BIN
```

---

## 2. One-Command Reproduction (`Makefile` + `requirements.txt`)

```bash
pip install -r requirements.txt    # Pinned Python dependencies

make golden        # UCI HAR download, float/QAT W8A8/W4A4, 2,947-vec bit-exact pytest
make sim           # 5 unit TBs + Icarus + Verilator 2,947x2 + Vivado xsim
make synth         # Yosys synth_xilinx DSP=0 & latch=0 check
make impl          # Vivado 2026.1 BD + impl + hard gates + OOC MAC + SDF timing sim
make fw            # Vitis 2026.1 ARM -O2 ELF + BOOT.BIN
make site-data     # IMU extractor validation + single-source metrics.json + RAG index
make test-site     # Studio pytest + Vercel /api/infer 2,947x2 + Chromium Playwright
make report        # Regenerate FINAL_REPORT.md, BENCHMARKS.md & proofs/
pytest -v tests/   # Number-consistency gate + 30-question RAG citation eval

# Live physical ZedBoard (J14 USB-UART, 115200 8N1)
python tools/hil_test.py --samples 300
python sw/uart_capture.py --port COM14
```

Full step-by-step bring-up & troubleshooting: [`docs/HARDWARE_BRINGUP.md`](../HARDWARE_BRINGUP.md) · Pinned package versions: [`requirements.txt`](../../requirements.txt) · Auto-downloaded UCI HAR dataset instructions & SHA-256: [`golden/README.md`](../../golden/README.md).

---

## 3. Repository Directory Map

| Folder | Contents |
|---|---|
| `rtl/` | All 5 mandatory PL Verilog modules, `ps4_bitserial_top.v`, OOC `mac_baseline_ref.v` |
| `golden/` | UCI HAR dataset loader, PyTorch float/QAT training, exact bit-serial Python reference, vector exporters |
| `tb/` | Self-checking module TBs (`mod1..mod5`), `tb_ps4_system.v`, `tb_post_impl_timing.v`, `verilator_main.cpp`, vectors |
| `vivado/` | Batch Tcl scripts (`package_ip.tcl`, `build_bd_and_impl.tcl`, `compare_mac_vivado.tcl`, `run_yosys_check.py`) & Digilent XDC |
| `sw/` | Bare-metal C firmware (`main.c`, `model_data.h`), `build_sw.py`, `deploy_zedboard.py`, `uart_capture.py` |
| `reports/` | Vivado 2026.1 `summary.json`, `.rpt` files, `FINAL_REPORT.md`, `BENCHMARKS.md`, Yosys JSON, `sim/` logs |
| `proofs/` | Separate per-rule proof docs (`01`..`10`) + CSV/JSON summary data |
| `release/` | Flashable `BOOT.BIN`, `.bit`, `.xsa`, `.elf`, `SHA256SUMS.txt` |
| `docs/` | Block diagrams, waveforms, charts, Vivado screenshots, `board_evidence/`, final 7-slide PPTX |
| `app/` & `judge_rag/` | Local Verilator/C Studio server (`app/`) and deployed Vercel WebSerial + RAG app (`judge_rag/`) |
| `tools/` & `tests/` | `hil_test.py`, `gen_site_data.py`, `gen_final_report.py`, `test_number_consistency.py`, `rag_eval.json` |
| `archive/review1/` | Superseded Review 1 slides & snapshots (kept strictly for audit history) |
