# Prebuilt ZedBoard Release Artifacts (`release/`)

Ready-to-run binary hardware/firmware outputs built from `main` for **Digilent ZedBoard (`xc7z020clg484-1` @ `100 MHz`)**.

---

## File Inventory

| File | Description | Load / Usage |
|---|---|---|
| `ps4_system_wrapper.bit` | Routed Programmable Logic bitstream (`0 DSP48E1`, `0` latches, `WNS = +1.413 ns @ 100 MHz`) | Loaded over JTAG (`J17 PROG`) via Vivado Hardware Manager or `python sw/deploy_zedboard.py` |
| `ps4_system_wrapper.xsa` | Vivado Xilinx Support Archive hardware handoff (`ps7_init.tcl`, block design metadata, bitstream) | Used by Vitis/XSDB to initialize DDR3, `FCLK_CLK0 = 100 MHz`, and build BSPs |
| `ps4_demo_app.elf` | Bare-metal ARM Cortex-A9 executable (`-O2`, AXI-DMA MM2S + AXI4-Lite driver + ARM C baseline + UART J14 `@JSON`) | Downloaded to Cortex-A9 Core 0 over JTAG via `xsdb` / `python sw/deploy_zedboard.py` |
| `BOOT.BIN` | Bootable Zynq SD-card image (`[bootloader] fsbl.elf` + `ps4_system_wrapper.bit` + `ps4_demo_app.elf`) | Copy directly onto root of a **FAT32** microSD card (`J12`), set `MIO4/5 = 3V3`, `SW8 = ON` |
| `SHA256SUMS.txt` | SHA-256 checksums for all 4 release binaries | Verify integrity before flashing |

---

## Verify Checksums

**PowerShell:**
```powershell
Get-FileHash release\ps4_system_wrapper.bit, release\ps4_system_wrapper.xsa, release\ps4_demo_app.elf, release\BOOT.BIN -Algorithm SHA256
Get-Content release\SHA256SUMS.txt
```

**Linux / macOS:**
```bash
cd release && sha256sum -c SHA256SUMS.txt
```

---

## Two Ways to Run on ZedBoard

1. **SD Card Standalone Boot (Zero JTAG Needed):**
   - Copy `release/BOOT.BIN` to the root directory of a **FAT32** microSD card and insert into slot `J12`.
   - Set ZedBoard jumpers: `JP9 (MIO4) = 3V3`, `JP10 (MIO5) = 3V3`, `JP7/JP8/JP11 = GND`, `J18 (VADJ) = 1V8`.
   - Connect laptop USB to **`J14` (`UART`)**, turn `SW8 = ON`, then run:
     ```bash
     python tools/hil_test.py --samples 50
     ```
2. **One-Command JTAG Launch (`J17 PROG`):**
   - Set `JP7..JP11 = GND`, `J18 = 1V8`, connect **`J17` (`PROG`)**, turn `SW8 = ON`, and run:
     ```bash
     python sw/deploy_zedboard.py
     ```
   - `sw/deploy_zedboard.py` automatically falls back to `release/` if `reports/` or `sw/build/` binaries are absent in a fresh clone.
