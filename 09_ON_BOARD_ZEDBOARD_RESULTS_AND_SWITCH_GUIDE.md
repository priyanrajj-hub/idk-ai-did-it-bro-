# 09 · On-Board ZedBoard Results, Photos, Video & Switch Guide

Physical ZedBoard (`CH0A11217`, `xc7z020clg484-1` @ `100 MHz`) running **`release/BOOT.BIN`** connected over USB-UART **`J14`** (`COM14`, `115200 8N1`) to the live Chrome WebSerial dashboard (`https://ps4-judge-rag.vercel.app`) and [`tools/hil_test.py`](tools/hil_test.py).

> **Zero external sensors, cameras, Pmods, or second boards (Rule 6 compliant).**

---

## 1. Live Video Demo — Physical `SW0` Toggle (`8-bit` ↔ `4-bit`)

- **[docs/board_evidence/demo_sw0_live_toggle.mp4](docs/board_evidence/demo_sw0_live_toggle.mp4)** (`7.33 MB` MP4 — flip switches live on the ZedBoard while LEDs, UART JSON, and WebSerial dashboard switch between **`9,874` cycles (`4-bit`)** and **`19,106` cycles (`8-bit`)** with zero reset!)

---

## 2. Live Hardware Logic & Physical Switch Map (`SW[7:0]` -> All 6 Processes)

Every time you toggle a physical slide switch on the Digilent ZedBoard (`SW[7:0]`), a deterministic 4-stage hardware pipeline runs end-to-end on silicon (`ps4_system_wrapper.bit` + `BOOT.BIN` `ps4_demo_app.elf`):

1. **PS GPIO & Switch Latch (`sw/main.c` -> AXI GPIO):** The ARM Cortex-A9 polls `SW[7:0]` with a `20 ms` debounce. **`SW0`** selects precision (`0` = **4-bit W4A4**, `1` = **8-bit W8A8**); **`SW7..SW1`** form a 7-bit sample selector `n` that indexes UCI HAR test vector **`idx = 2 * n`** from `sw/model_data.h`.
2. **AXI-DMA Transfer (`0x4040_0000` -> PL HP0):** The ARM flushes L1/L2 cache and streams the `561` signed `int8` input features into PL Module 1 (`M1`: `bitplane_serializer`) over 32-bit `AXI4-Stream` (`TVALID`/`TREADY`/`TLAST`) while writing control/expected labels over `AXI4-Lite` (`0x4000_0000`).
3. **5-Module MAC-Free PL Compute (`ps4_core_0` @ `100 MHz`, `0 DSP48E1`):** `M3` (`precision_ctrl`) latches `SW0` at `IDLE -> LOAD`; `M1` extracts LSB-first bit planes (`4` or `8` planes); `M2` (`pe_array`, `P = 16` PEs) performs pure LUT6 shift-and-add (subtracting the MSB sign plane) into `26`-bit accumulators (`(* use_dsp = "no" *)`) across `561 -> 64 -> 6`; `M4` (`post_proc`) applies bias, ReLU, arithmetic power-of-two shift, saturation, and hardware `ArgMax`.
4. **Live Output (`M5` + `LD[7:0]` + WebSerial `@JSON`):** `M5` (`axi_demo_if`) latches the predicted class (`PREDICTION`), cycle count (`9,874` cyc in 4-bit or `19,106` cyc in 8-bit), and `0 DSP48E1` status into `AXI4-Lite` registers, drives the physical LEDs **`LD[7:0]`**, and streams a telemetry packet over UART (`115200 8N1`) so the website updates the Hologram, Logits, LEDs, Switch mirrors, and Terminal in real time.

- **Exact `LD[7:0]` LED Bit Map:** `LD7 = 0-DSP48` flag (always ON) · `LD6 = DONE` toggle · `LD5 = BUSY` · `LD4 = OK` (PL prediction == dataset ground truth) · `LD3 = MODE` (`0` = 4-bit, `1` = 8-bit) · `LD2 LD1 LD0 = predicted class (0..5)`.

### All 6 Activity Switch Combinations (`SW0 = 0` for 4-bit / `SW0 = 1` for 8-bit)

Every combination below passes **both** 4-bit (`W4A4`) and 8-bit (`W8A8`) bit-exact against `golden/` (`LD4 = OK` always ON):

| # | Activity (Process) | Class | Flip These Switches UP (`rest OFF`) | `n = SW[7:1]` (`hex`) | Sample Index (`2 * n`) | `LD2 LD1 LD0` | Hologram Pose & Board Cycles (`4b` / `8b`) |
|---|---|---|---|---|---|---|---|
| **1** | **Standing** | `4` | *(None — All OFF)* | `0` (`0x00`, `0000000`) | `#000` | `1 0 0` | Standing (`9,874` / `19,106` cyc) — verified Capture 1 |
| **2** | **Sitting** | `3` | **`SW5 + SW1`** | `17` (`0x11`, `0010001`) | `#034` | `0 1 1` | Seated bench (`9,874` / `19,106` cyc; `#032` = `SW5` in 8b Capture 5) |
| **3** | **Laying** | `5` | **`SW6`** | `32` (`0x20`, `0100000`) | `#064` | `1 0 1` | Supine cot (`9,874` / `19,106` cyc) — verified Capture 3 |
| **4** | **Walking** | `0` | **`SW6 + SW4`** | `40` (`0x28`, `0101000`) | `#080` | `0 0 0` | Walking stride (`9,874` / `19,106` cyc) — verified Capture 6 |
| **5** | **Walking Downstairs** | `2` | **`SW7`** | `64` (`0x40`, `1000000`) | `#128` | `0 1 0` | Descending stairs (`9,874` / `19,106` cyc) — verified Capture 2 |
| **6** | **Walking Upstairs** | `1` | **`SW7 + SW3`** | `68` (`0x44`, `1000100`) | `#136` | `0 0 1` | Climbing stairs (`9,874` / `19,106` cyc; `#144` = `SW7+SW4` Capture 4) |

- **`SW0` Precision Toggle (independent of `#1–#6`):** Flip **`SW0` DOWN (`0`)** for `4-bit W4A4` (`9,874` cycles, `98.74 us`, `LD3 = OFF`) or **`SW0` UP (`1`)** for `8-bit W8A8` (`19,106` cycles, `191.06 us`, `LD3 = ON`, `1.935x` cycle gap).
- **Pushbuttons:** `BTNL` = prev sample · `BTNU` = next sample · `BTND` = compare 8b vs 4b (`BOTH`) · `BTNC` = restore `SW0` & burst `50` · `BTNR` = sweep `300`.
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
