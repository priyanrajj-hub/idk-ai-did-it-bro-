# Step-by-Step Digilent ZedBoard Hardware Bring-Up Guide

> **What is this file?** Foolproof, numbered hardware bring-up instructions for booting, programming, controlling switches/buttons, and running live USB-UART / WebSerial / Hardware-in-the-Loop (HIL) tests on the Digilent ZedBoard (`xc7z020clg484-1`).

---

## 1. Physical Connections & Boot Jumpers (Before Powering On)
1. **Select Boot Mode (`JP7..JP11` next to the FMC connector):**
   - **JTAG Mode (recommended for 1-click USB deployment):** Set **all 5 jumpers `JP7..JP11` to `GND` (`0`)**.
   - **SD-Card Standalone Boot Mode:** Copy `sw/build/BOOT.BIN` to a `FAT32` microSD card, insert it into `J12`, and set **`JP7=GND`, `JP8=GND`, `JP9=3V3`, `JP10=3V3`, `JP11=GND`**.
2. **Connect BOTH USB Cables to Your PC:**
   - **Micro-USB `J17` (`PROG`):** Digilent JTAG cable for programming `reports/ps4_system_wrapper.bit` and `sw/build/ps4_demo_app.elf`.
   - **Micro-USB `J14` (`UART`):** Cypress USB-UART serial bridge (`115200 8N1`, Windows `COMx` — e.g., `COM14`).
3. **Power ON (`SW8`):** Flip power switch `SW8` ON; wait for the green `POWER` LED (`LD13`). If booting from SD (`BOOT.BIN`), `LD12` (`DONE`) turns blue/green within ~2 seconds.

---

## 2. Program the Bitstream & Run Firmware via Vivado / XSDB
Run directly from repo root on the Lab PC (or open Vivado Hardware Manager GUI -> *Open Target -> Auto Connect -> Program Device* with `reports/ps4_system_wrapper.bit`):

```powershell
# 1-Command JTAG Deployment (Programs PL bitstream + PS7 init + ps4_demo_app.elf):
python sw/deploy_zedboard.py
```

---

## 3. Connect Serial Console (`115200 8N1`) or Website WebSerial
- **Web App (`Chrome` / `Edge`):** Open `https://ps4-judge-rag.vercel.app` (or local `http://127.0.0.1:8080`) -> click **Connect ZedBoard** -> select the ZedBoard `USB-UART (COM14)` port.
- **Terminal (`PuTTY` / `TeraTerm` / `python`):** `115200 baud`, `8` data bits, `No` parity, `1` stop bit (`8N1`).

### Expected Boot Banner on `J14`
```text
=== Zed Rush PS 4: MAC-Free Bit-Serial Neural Accelerator ===
MAGIC=0x5053 | DSP48=0 (flag=1) | SW0=0 | ...
@JSON {"cmd":"READY","magic":"0x5053","dsp0":1,...}
```

---

## 4. Exact ZedBoard Switch (`SW[7:0]`) & Button (`BTN[4:0]`) Map — How to Hit All 6 Activities!

The board uses **`SW0` (rightmost switch, Pin `F22`)** for **Precision Mode** (`DOWN/0 = 4-bit W4A4 fast`, `UP/1 = 8-bit W8A8 accurate`), and **`SW[7:1]` (7 left switches)** to pick **Sample Index = `2 * SW[7:1]`** (`0, 2, 4, ..., 254` in `sw/model_data.h`).

| Activity Class (`0..5`) | Exact `SW[7:1]` Binary (`SW7..SW1`) | Which Switches UP (`1`) | Sample `idx` | Truth |
|---|---|---|---|---|
| **`4` — STANDING** | `0000000` (all down) | None | `#000` | `STANDING` |
| **`3` — SITTING** | `0010000` | **`SW5` UP** (`16`) | `#032` | `SITTING` |
| **`5` — LAYING** | `0011100` | **`SW5, SW4, SW3` UP** (`28`) | `#056` | `LAYING` |
| **`0` — WALKING** | `0101000` | **`SW6, SW4` UP** (`40`) | `#080` | `WALKING` |
| **`2` — WALKING_DOWNSTAIRS** | `0110111` (or `0111000`) | **`SW6, SW5, SW4` UP** (`56`) | `#112` | `DOWNSTAIRS` |
| **`1` — WALKING_UPSTAIRS** | `1000011` (or `1000100`) | **`SW7, SW3` UP** (`68`) | `#136` | `UPSTAIRS` |

- **Pushbuttons (`BTN[4:0]`):**
  - **`BTNU` (Up):** Next sample (`idx + 1`)
  - **`BTNL` (Left):** Previous sample (`idx - 1`)
  - **`BTND` (Down):** Run side-by-side **8-bit vs 4-bit** comparison on current sample
  - **`BTNC` (Center):** Burst of `50` samples in current `SW0` mode
  - **`BTNR` (Right):** Full `300`-sample sweep in current `SW0` mode
- **Board LEDs (`LD[7:0]`):** `LD7 = 1` (0-DSP48 proof), `LD6 = Done toggle`, `LD5 = Busy`, `LD4 = Prediction matches Truth`, `LD3 = SW0 Mode (1=8b, 0=4b)`, `LD[2:0] = Predicted Class 0..5` in binary (`000`..`101`).

---

## 5. Run Automated Hardware-in-the-Loop Verification
```powershell
python tools/hil_test.py --port COM14 --samples 50
# Offline CI test without hardware:
python3 tools/hil_test.py --mock --samples 50
```

---

## 6. Six Most Common Failures & Exact Fixes

| # | Symptom | Root Cause | Exact Fix |
|---|---|---|---|
| 1 | `Open Target -> Auto Connect` sees no FPGA | USB plugged into `J14 UART` only, or driver missing | Plug Micro-USB into **`J17 PROG`**, flip `SW8` ON, install Digilent Adept cable drivers. |
| 2 | `DONE` LED (`LD12`) never lights from SD card | Jumpers still set to JTAG (`00000`) or `BOOT.BIN` in wrong partition | Format card **FAT32**, copy `sw/build/BOOT.BIN` to root, set `JP9=3V3, JP10=3V3` (`JP7,8,11=GND`). |
| 3 | WebSerial connects but shows garbage characters | Wrong baud rate or wrong COM port selected | Disconnect other serial terminals (PuTTY/TeraTerm lock COM port!), reconnect at **`115200 8N1`**. |
| 4 | Flipping `SW0` does not switch between 4b and 8b | An earlier `MODE 0` or `MODE 1` UART command enabled software override | Send `MODE auto` on UART console (or flip `SW0` in latest `BOOT.BIN` which clears software override automatically). |
| 5 | `arm_us` prints `0.0 us` on board | Older Vitis 2026.1 ELF without Global Timer wake fix (`xiltimer`) | Rebuild & flash `sw/build/ps4_demo_app.elf` (`global_timer_ensure_started()` calls `usleep(1)` and enables `0xF8F00208`). |
| 6 | PL cycles read `19,106` / `9,874` instead of `18,544` / `9,312` | Board holds an older bitstream that includes `562` AXIS-RX clocks inside `cycle_count` | Flash latest `reports/ps4_system_wrapper.bit` & `sw/build/BOOT.BIN` (`sw/deploy_zedboard.py`). |
