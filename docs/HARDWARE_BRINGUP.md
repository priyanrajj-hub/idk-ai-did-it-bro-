# ZedBoard Physical Hardware Bring-Up Checklist (`docs/HARDWARE_BRINGUP.md`)

**Target Hardware:** Digilent ZedBoard (`xc7z020clg484-1`) + Windows/Linux Laptop  
**Platform Mandate:** ZedBoard + laptop only (no external sensors, Pmods, cameras, FMC, or second board).  
**Pre-Built Tracked Release Binaries (`release/` — or rebuilt in `reports/` & `sw/build/` via `make impl` + `make fw`):**  
- PL Bitstream: `release/ps4_system_wrapper.bit` (also generated in `reports/ps4_system_wrapper.bit`)  
- Hardware Handoff: `release/ps4_system_wrapper.xsa` (also generated in `reports/ps4_system_wrapper.xsa`)  
- ARM Bare-Metal ELF (`-O2`): `release/ps4_demo_app.elf` (also generated in `sw/build/ps4_demo_app.elf`)  
- SD Card Image: `release/BOOT.BIN` (also generated in `sw/build/BOOT.BIN`)  
- Checksums: `release/SHA256SUMS.txt`

---

## Step 1: Configure ZedBoard Boot Jumpers & Power
- **Option A — JTAG Bring-Up (Recommended for live hackathon debugging):**
  1. Set ZedBoard mode jumpers `JP7..JP11` to **Cascaded JTAG Boot**: all `JP7`, `JP8`, `JP9`, `JP10`, `JP11` connected to **`GND`** (Cascade / Independent JTAG mode per Digilent ZedBoard Reference Manual).
- **Option B — Standalone SD Card Boot:**
  1. Format a microSD card as **FAT32** and copy `release/BOOT.BIN` to its root directory (`/`).
  2. Insert microSD card into ZedBoard slot `J12`.
  3. Set `JP7..JP11` to **SD Card Boot**: `MIO4` (`JP9`) = `3V3`, `MIO5` (`JP10`) = `3V3`, `MIO2/3/6` (`JP7/8/11`) = `GND`.
- Ensure **`VADJ SELECT` jumper (`J18`)** is at **`1V8`** (default `1.8V`, required by `LVCMOS18` constraints on `SW0..SW7` and `BTN[4:0]` in `vivado/xdc/zedboard_ps4.xdc`).
- Verify board power switch `SW8` is `OFF` before plugging cables.

## Step 2: Connect USB Cables (`J17 PROG` & `J14 UART`)
1. Plug `12V / 5A` power brick into barrel jack `J20`.
2. Connect micro-USB cable #1 from laptop to **`J17` (`PROG`)** (Digilent onboard JTAG programmer — needed only for Option A JTAG / Vivado Hardware Manager).
3. Connect micro-USB cable #2 from laptop to **`J14` (`UART`)** (Cypress USB-UART bridge wired to Zynq `ps7_uart_1` MIO48..49).
4. Flip `SW8` power switch to **`ON`** — green power LED (`LD13`) lights up immediately.

## Step 3: Verify Serial COM Port & Open Terminal (`115200 8N1`)
1. Detect assigned UART port on laptop:
   ```powershell
   python tools/hil_test.py --list
   ```
   *(On Windows, look for `USB-UART` / `Cypress` / `Silicon Labs` COM port, e.g. `COM4`; on Linux `/dev/ttyACM0` or `/dev/ttyUSB0`.)*
2. Optionally monitor raw UART in a separate terminal (115200 baud, 8N1, no parity, 1 stop bit):
   ```powershell
   python sw/uart_capture.py --port COM4
   ```
   *(Close any extra serial terminal before running `tools/hil_test.py` or connecting via WebSerial so the COM port is not locked.)*

## Step 4: Program FPGA Bitstream & Launch Bare-Metal ARM ELF
- **One-Command Method (`xsdb` batch):**
  ```powershell
  python sw/deploy_zedboard.py
  ```
- **OR Manual Vivado Hardware Manager + XSDB Method:**
  1. Open **Vivado 2026.1** (launch `vivado` from your install's `bin/` directory) -> **Open Hardware Manager** -> **Open Target** -> **Auto Connect**.
  2. Click **Program Device** -> select `release/ps4_system_wrapper.bit` -> **Program** (blue `DONE` LED `LD12` illuminates on ZedBoard).
  3. Run **Xilinx XSDB** (`xsdb` from your Vitis 2026.1 install's `bin/` directory) and execute:
     ```tcl
     connect
     targets -set -filter {name =~ "*Cortex-A9*#0*"}
     source ps7_init.tcl
     ps7_init
     ps7_post_config
     dow release/ps4_demo_app.elf
     con
     ```

## Step 5: Expected Boot Output (`115200 8N1`)
Upon launch, `ps4_demo_app.elf` immediately runs a verification banner and 300-vector PL vs. ARM Cortex-A9 C baseline benchmark over UART `J14`:
```text
========================================================================
  ZedBoard PS 4: MAC-Free Bit-Serial Neural Computation Engine
  xc7z020clg484-1 @ 100 MHz | Dataset: UCI HAR (561 -> 64 -> 6)
========================================================================
PL Status: 0x5053... | Magic: 0x5053 (OK) | 0-DSP48 Flag: 1
...
================ SUMMARY BENCHMARK (N=300, Live Measured) ================
8-bit (W8A8): Acc=.../300 | BitExact=300/300 | ArmMatch=300/300 | PL=19106 cyc (191.0us) | DMA+PL=... | ARM=...us (...x)
4-bit (W4A4): Acc=.../300 | BitExact=300/300 | ArmMatch=300/300 | PL=9874 cyc (98.7us) | DMA+PL=... | ARM=...us (...x)
8b->4b PL Cycle Ratio: 1.93x | 0-DSP48 Verified: YES
[LIVE DEMO] SW0=4b/8b | SW[7:1]=SampleIdx | BTNC=50-Burst | BTNU/L=Step | BTND=8b-vs-4b | BTNR=300-Sweep | UART=HELP
```
And ZedBoard LED **`LD7`** turns solid ON (`0-DSP48` verified flag from PL `STATUS[4]`).

## Step 6: Run Automated HIL Proof & Regenerate Website Metrics
1. Close any blocking serial monitor on `COM4`.
2. Run full HIL verification & save real measurements into **`reports/hil.json`**:
   ```powershell
   python tools/hil_test.py --port COM4 --samples 50
   ```
3. Regenerate **`judge_rag/public/data/metrics.json`**, **`reports/FINAL_REPORT.md`**, and re-verify website parity:
   ```powershell
   make site-data
   make test-site
   make report
   ```
4. **Live WebSerial Connect:** Open `https://ps4-judge-rag.vercel.app` (or local `app/server.py`) in Chrome/Edge -> click **`Connect ZedBoard`** -> pick the J14 `COMx` port -> flip `SW0` / click `BTND` live!

## Step 7: Physical Board Controls for Judges
- **`SW0` (Pin `F22`):** Slide UP (`1`) = **8-bit W8A8** (`19,106` cyc); Slide DOWN (`0`) = **4-bit W4A4** (`9,874` cyc).
- **`SW[7:1]`:** Selects test vector index (`0..299` in steps of `2`).
- **`BTNC` / `BTND` / `BTNL` / `BTNR` / `BTNU`:** Burst 50 / Compare 8b vs 4b / Prev vector / 300-Sweep / Next vector.
- **`LD[7:0]`:** `LD[2:0]` = predicted class (`0..5`), `LD3` = active precision (`8b=1`), `LD4` = match truth, `LD5` = busy, `LD6` = done toggle, `LD7` = `0-DSP48` indicator.

---

## Step 8: Troubleshooting Top 6 Bring-Up Failures

| # | Symptom | Root Cause | Exact Fix |
|---|---|---|---|
| 1 | **No COM port appears on laptop (`hil_test.py --list` empty)** | Plugged into `J17` only (`PROG`), missing `J14` (`UART`), or missing Cypress USB-UART driver. | Plug micro-USB into **`J14` (`UART`)** on the opposite side from `J17`; install Cypress USB-UART VCP driver if Windows shows unknown device in Device Manager. |
| 2 | **Vivado `Open Target` cannot find `xc7z020_1`** | `JP7..JP11` set for SD Boot or `J17` USB cable loose or `SW8` off. | Turn `SW8` ON, connect `J17`, confirm `LD13` green LED is ON, and ensure no other `hw_server` holds the Digilent cable. |
| 3 | **DMA timeout (`ERR: DMA/PL timeout on sample ...`)** | Bitstream wasn't loaded before running `.elf`, or `ps7_post_config` wasn't called after `fpga` (PL resets/clocks disabled or HP0 level shifters gated!). | Run **`python sw/deploy_zedboard.py`** (or manually run `fpga` -> `ps7_init` -> **`ps7_post_config`** -> `dow` in exact order). Verify blue `DONE` LED `LD12` is lit. |
| 4 | **`0xDEAD_BEEF` / wrong `Magic` on `0x4000_0000`** | Older `.xsa`/bitstream mismatched `sw/build/ps4_demo_app.elf` base address or PL `FCLK_CLK0` didn't start. | Rebuild both with `make impl` + `make fw`, re-program via `deploy_zedboard.py`. Confirm `ps7_init` configures `FCLK_CLK0 = 100 MHz`. |
| 5 | **Garbage characters on UART terminal** | Wrong baud rate or plugged into wrong terminal settings. | Set `115200` baud, `8` data bits, `No` parity, `1` stop bit (`8N1`), hardware flow control `OFF`. |
| 6 | **Chrome WebSerial says `Access Denied` or `Failed to open serial port`** | Another terminal (`PuTTY`, `TeraTerm`, `uart_capture.py`, `hil_test.py`) already holds `COMx` open. | Close all serial terminals/scripts holding `COMx`, then click **`Connect ZedBoard`** again in Chrome/Edge. |
