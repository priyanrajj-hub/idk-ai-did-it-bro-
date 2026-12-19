# 09 · On-Board ZedBoard Results, Photos, Video & Switch Guide

Physical ZedBoard (`CH0A11217`, `xc7z020clg484-1` @ `100 MHz`) running **`release/BOOT.BIN`** connected over USB-UART **`J14`** (`COM14`, `115200 8N1`) to the live Chrome WebSerial dashboard (`https://ps4-judge-rag.vercel.app`) and [`tools/hil_test.py`](tools/hil_test.py).

> **Zero external sensors, cameras, Pmods, or second boards (Rule 6 compliant).**

---

## 1. Live Video Demo — Physical `SW0` Toggle (`8-bit` ↔ `4-bit`)

- **[docs/board_evidence/demo_sw0_live_toggle.mp4](docs/board_evidence/demo_sw0_live_toggle.mp4)** (`7.33 MB` MP4 — flip switches live on the ZedBoard while LEDs, UART JSON, and WebSerial dashboard switch between **`9,874` cycles (`4-bit`)** and **`19,106` cycles (`8-bit`)** with zero reset!)

---

## 2. How to Flip the Switches (`SW[7:0]`) to Reach All 6 Classes

- **`SW0`** selects precision: **DOWN (`0`) = 4-bit fast (`9,874` cyc)** | **UP (`1`) = 8-bit accurate (`19,106` cyc)**.
- **`SW7..SW1`** form a 7-bit binary number `n` (`SW7 = 64`, `SW1 = 1`); the firmware runs stored UCI HAR test sample **`index = 2 × n`**.

| Activity (Class Code) | Flip These Switches UP (`SW7..SW1`) | `n = SW[7:1]` | Sample Index (`2 × n`) | `LD2 LD1 LD0` | Verified on Board |
|---|---|---|---|---|---|
| **Walking (`0`)** | `SW6`, `SW4` | `40` (`0101000`) | `#80` | `0 0 0` | Yes (Capture 6, `9,874` cyc) |
| **Walking Upstairs (`1`)** | `SW7`, `SW4` *(or `SW7, SW3` -> `#136`)* | `72` (`1001000`) | `#144` | `0 0 1` | Yes (Capture 4, `19,106` cyc) |
| **Walking Downstairs (`2`)** | `SW7` only *(or `SW6, SW5, SW4` -> `#112`)* | `64` (`1000000`) | `#128` | `0 1 0` | Yes (Capture 2, `9,874` cyc) |
| **Sitting (`3`)** | `SW5` | `16` (`0010000`) | `#32` | `0 1 1` | Yes (Capture 5, `19,106` cyc) |
| **Standing (`4`)** | None (all down) | `0` (`0000000`) | `#0` | `1 0 0` | Yes (Capture 1, `9,874` cyc) |
| **Laying (`5`)** | `SW6` | `32` (`0100000`) | `#64` | `1 0 1` | Yes (Capture 3, `9,874` cyc) |

- **Pushbuttons:** `BTNL` = prev sample · `BTNU` = next sample · `BTND` = compare 8b vs 4b · `BTNC` = restore `SW0` & burst `50` · `BTNR` = sweep `300`.
- **Note:** If a UART/web command forced a mode override, press **`BTNC`** or send `set mode sw0` to return control to physical `SW0`.

---

## 3. Physical ZedBoard Photos & Jumpers

| Powered Board (`POWER`, `DONE`, `LD[7:0]` Lit) | Close-Up (`LD7=0DSP`, `LD6=DONE`, `LD4=OK`) |
|---|---|
| ![Powered ZedBoard with DONE and user LEDs lit](docs/board_evidence/05_zedboard_powered_done_leds_lit.jpg) | ![Close-up of live ZedBoard LEDs POWER DONE and MIO jumpers](docs/board_evidence/11_zedboard_closeup_leds_done_power.jpg) |

| `VADJ = 1V8` & Switch Labels (`SW0..SW7`) | `MIO` SD Boot Jumpers & `J17 PROG` |
|---|---|
| ![Close-up of ZedBoard switches and VADJ 1V8](docs/board_evidence/02_zedboard_switches_buttons_vadj.jpg) | ![MIO jumpers and J17 PROG](docs/board_evidence/03_zedboard_mio_jumpers_j17_prog.jpg) |

| Full Laptop Bench Setup |
|---|
| ![Bench wiring](docs/board_evidence/04_zedboard_laptop_bench_wiring.jpg) |

### Vivado 2026.1 Hardware Manager — `xc7z020_1` Programmed Live (`210248B77DE3`)
![Vivado Hardware Manager xc7z020_1 Programmed](docs/screenshots/20_vivado_hw_manager_programmed.png)

---

## 4. Live UART (`COM14`, `115200 8N1`) & Chrome WebSerial Captures

| `hil_test.py --samples 50` PASS (`50/50` Bit-Exact) | Live `SW0` Flip (`9,874` vs `19,106` cyc) |
|---|---|
| ![HIL 50-sample PASS](docs/board_evidence/06_hil_50vectors_300sweep_pass.png) | ![UART SW0 4b vs 8b toggle](docs/board_evidence/08_uart_sw0_4b_vs_8b_toggle.png) |

| Live `@JSON GPIO_SW` Stream | Chrome WebSerial Connected (`COM14`) |
|---|---|
| ![UART GPIO_SW JSON stream](docs/board_evidence/07_uart_gpio_sw_json_stream.png) | ![Live WebSerial dashboard connected to COM14](docs/board_evidence/10_webserial_live_connected_com14.jpg) |

Raw v1 capture file: [`docs/board_evidence/hil_v1_raw_uncalibrated.json`](docs/board_evidence/hil_v1_raw_uncalibrated.json) · Full inventory: [`docs/board_evidence/README.md`](docs/board_evidence/README.md).

---

## 5. All 6 Activity Classes Verified Live on ZedBoard (`COM14`, Figures 8–13 of Paper)

*(Note: these live `COM14` captures were recorded against the earlier deployed Vercel frontend before `metrics.json` unification; current `main` loads `WNS +1.413 ns` directly from `reports/summary.json`, and the `AXI-DMA` tile reflects the firmware timer divider bug noted in [10_LIMITATIONS_AND_HONEST_TRADEOFFS.md](10_LIMITATIONS_AND_HONEST_TRADEOFFS.md). All PL register predictions and `9,874` / `19,106` cycle counters are exact hardware readings.)*

| Capture 1 · **Standing (`4`)** · `SW[7:1]=0` (`#000`), `SW0=0` (`9,874` cyc) | Capture 2 · **Walking Downstairs (`2`)** · `SW7 UP` (`#128`), `SW0=0` (`9,874` cyc) |
|---|---|
| ![Standing 4-bit live capture](docs/board_evidence/capture_01_standing_4b_9874cyc.png) | ![Walking Downstairs 4-bit live capture](docs/board_evidence/capture_02_walking_downstairs_4b_9874cyc.png) |

| Capture 3 · **Laying (`5`)** · `SW6 UP` (`#064`), `SW0=0` (`9,874` cyc) | Capture 4 · **Walking Upstairs (`1`)** · `SW7+SW4 UP` (`#144`), `SW0=1` (`19,106` cyc) |
|---|---|
| ![Laying 4-bit live capture](docs/board_evidence/capture_03_laying_4b_9874cyc.png) | ![Walking Upstairs 8-bit live capture](docs/board_evidence/capture_04_walking_upstairs_8b_19106cyc.png) |

| Capture 5 · **Sitting (`3`)** · `SW5 UP` (`#032`), `SW0=1` (`19,106` cyc) | Capture 6 · **Walking (`0`)** · `SW6+SW4 UP` (`#080`), `SW0=0` (`9,874` cyc) |
|---|---|
| ![Sitting 8-bit live capture](docs/board_evidence/capture_05_sitting_8b_19106cyc.png) | ![Walking 4-bit live capture](docs/board_evidence/capture_06_walking_4b_9874cyc.png) |
