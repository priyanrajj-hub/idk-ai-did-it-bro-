# Physical ZedBoard Bring-Up (Simple Step-by-Step)

**What is this file?** This is a short, beginner-friendly guide to plugging in the real ZedBoard and running our live demo and HIL test.

Abbreviations used here: **HIL** (Hardware-in-the-Loop, automated test against the real board), **JTAG** (Joint Test Action Group programming port `J17`), **UART** (Universal Asynchronous Receiver-Transmitter serial port `J14`), **SD** (Secure Digital memory card), **ELF** (Executable and Linkable Format ARM program), **XSA** (Xilinx Support Archive hardware handoff), **BOOT.BIN** (Zynq SD-card boot image), **SW0** (slide switch 0), **LD0..LD7** (user LEDs), **DSP48E1** (hardware multiplier slice).

> **Prebuilt Release Binaries:** Pre-built `ps4_system_wrapper.bit`, `ps4_system_wrapper.xsa`, `ps4_demo_app.elf`, `BOOT.BIN`, and `SHA256SUMS.txt` are committed directly under `release/` (see `release/README.md`). You can also rebuild them from source on a Vivado/Vitis host via [RUN_ON_LAB_PC.md](RUN_ON_LAB_PC.md).

## 1. Cables and Jumpers
1. Set `VADJ` jumper `J18` to **`1V8`** (required for the switches and buttons in `vivado/xdc/zedboard_ps4.xdc`).
2. Keep power switch `SW8` **`OFF`**.
3. Pick your boot mode:
   - **JTAG (easiest for live debugging):** Set `JP7..JP11` all to **`GND`**.
   - **SD Card (standalone):** Copy `release/BOOT.BIN` to a FAT32 microSD card, insert in `J12`, set `JP9` (`MIO4`) and `JP10` (`MIO5`) to **`3V3`**, others **`GND`**.
4. Plug `12V / 5A` power into `J20`, micro-USB #1 into **`J17` (`PROG`)**, and micro-USB #2 into **`J14` (`UART`)**.
5. Flip `SW8` **`ON`**. Green power light `LD13` turns on.

## 2. Program & Launch (JTAG Option)
Run on the lab PC:
```bash
python sw/deploy_zedboard.py
```
If successful, the blue `DONE` LED (`LD12`) lights up, and **`LD7`** turns solid ON (`0-DSP48` indicator).

## 3. Capture Live Benchmarks & HIL Proof (`reports/hil.json`)
Close any open serial terminal (`PuTTY`, `TeraTerm`, etc.) so the port is free, then run:
```bash
python tools/hil_test.py --list
python tools/hil_test.py --port <YOUR_PORT> --samples 50
```
Replace `<YOUR_PORT>` with `COM4` (Windows) or `/dev/ttyACM0` / `/dev/ttyUSB0` (Linux).

This runs real board tests over `115200 8N1` UART, compares against `golden/vectors/`, and writes **`reports/hil.json`** with measured ARM C baseline time, DMA+PL time, and speedup.

## 4. Controls to Show Judges on the Board
- **`SW0` (pin `F22`):** `UP (1)` = `8-bit` (`19,106` cyc), `DOWN (0)` = `4-bit` (`9,874` cyc).
- **`SW[7:1]`:** Picks sample index (`0..299` in steps of `2`).
- **`BTNC`:** 50-sample burst benchmark.
- **`BTND`:** Side-by-side `8-bit` vs. `4-bit` run on the same sample.
- **`BTNL` / `BTNU`:** Step previous / next sample.
- **`BTNR`:** Full 300-sample sweep.
- **`LD[2:0]`:** Predicted class (`0..5`); **`LD3`:** mode (`1 = 8b`); **`LD4`:** matches truth; **`LD5`:** busy; **`LD6`:** toggles on each done; **`LD7`:** `1` (`0-DSP48` build indicator).

## 5. Refresh Website & Reports After Real Capture
```bash
python tools/gen_site_data.py
python tools/gen_final_report.py
```
For full troubleshooting (missing COM port, DMA timeout, wrong magic), see [HARDWARE_BRINGUP.md](HARDWARE_BRINGUP.md).
