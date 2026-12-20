# Physical ZedBoard Hardware Evidence (`docs/board_evidence/`)

**Target Hardware:** Digilent ZedBoard (`xc7z020clg484-1` @ `100 MHz` PL clock) + Laptop USB (`J14` UART / `J17` PROG / `J12` SD)  
**Platform Compliance:** ZedBoard + laptop only — zero external sensors, cameras, Pmods, FMC cards, or second boards.

---

## 1. Required Hardware Evidence Checklist

| Item | Requirement | Status | Artifact(s) in Repository |
|---|---|---|---|
| **1. Board Photo with LEDs Lit** | Show powered ZedBoard with green `LD13 POWER`, blue `LD12 DONE`, and user red `LD[7:0]` LEDs glowing (`LD7 = 0-DSP48`) | **CAPTURED** | [05_zedboard_powered_done_leds_lit.jpg](05_zedboard_powered_done_leds_lit.jpg) (plus setup photos `01`–`04`) |
| **2. UART Console Screenshot (`115200 8N1`)** | Capture `J14` UART `@JSON` telemetry showing bit-exact inference & `SW0` 4b/8b switching (`9,874` vs `19,106` cycles) | **CAPTURED** | [06_hil_50vectors_300sweep_pass.png](06_hil_50vectors_300sweep_pass.png), [07_uart_gpio_sw_json_stream.png](07_uart_gpio_sw_json_stream.png), [08_uart_sw0_4b_vs_8b_toggle.png](08_uart_sw0_4b_vs_8b_toggle.png) |
| **3. 30-Second Video Flipping `SW0`** | Live camera video showing physical `SW0` & `SW[7:1]` toggle changing `8-bit` (`19,106` cyc) <-> `4-bit` (`9,874` cyc) on the web UI & board LEDs without reset | **CAPTURED** | [demo_sw0_live_toggle.mp4](demo_sw0_live_toggle.mp4) (`7.33 MB` MP4) |
| **4. Historical `reports/hil.json` & Canonical `N=300`** | Earlier 50-sample HIL capture (`hil.json`, history) + canonical `N=300` `all_benchmarks_suite` capture (`benchmarks_n300.json`) | **CAPTURED** | [`../../reports/benchmarks_n300.json`](../../reports/benchmarks_n300.json), [`../../reports/hil.json`](../../reports/hil.json) *(50-sample historical)*, [15_zedboard_hil_50_of_50_pass_com14.png](15_zedboard_hil_50_of_50_pass_com14.png), [18_zedboard_all_benchmarks_suite_clean_table_com14.png](18_zedboard_all_benchmarks_suite_clean_table_com14.png) |

---

## 2. File Inventory & Verification Notes

| File | Captured / Verified Content |
|---|---|
| [01_zedboard_overview_unpowered.jpg](01_zedboard_overview_unpowered.jpg) | Top view of Digilent ZedBoard (`CH0A11217`, `XC7Z020` under heatsink, `SW[7:0]`, `BTN[4:0]`, `LD[7:0]`). |
| [02_zedboard_switches_buttons_vadj.jpg](02_zedboard_switches_buttons_vadj.jpg) | Close-up showing `VADJ SELECT` (`J18`) jumper at `1V8` (required for `LVCMOS18` bank 35 switches/buttons) and pin labels `SW0 (F22)`..`SW7 (M15)`, `LD0..LD7`. |
| [03_zedboard_mio_jumpers_j17_prog.jpg](03_zedboard_mio_jumpers_j17_prog.jpg) | Top-right `MIO2..MIO6` (`JP7..JP11`) jumper bank, `12V` barrel power (`J20`), and `J17 PROG` micro-USB wiring. |
| [04_zedboard_laptop_bench_wiring.jpg](04_zedboard_laptop_bench_wiring.jpg) | Bench setup connecting ZedBoard to laptop USB port with `BOOT.BIN` SD boot configured (`MIO4/5 = 3V3`, `MIO2/3/6 = GND`). |
| [05_zedboard_powered_done_leds_lit.jpg](05_zedboard_powered_done_leds_lit.jpg) | Live running ZedBoard: green `POWER` (`LD13`), blue `DONE` (`LD12`), USB-UART `J14` cable connected, and glowing user red LEDs (`LD7`, `LD6`, `LD4`, `LD1`, `LD0`). |
| [06_hil_50vectors_300sweep_pass.png](06_hil_50vectors_300sweep_pass.png) | PowerShell capture of `python tools/hil_test.py --samples 50` on `COM14`: `PASS [HIL]: 50/50 vectors bit-exact + infer_features + 300-sweep OK`. |
| [07_uart_gpio_sw_json_stream.png](07_uart_gpio_sw_json_stream.png) | Real USB-UART `@JSON GPIO_SW` packets streaming live on `SW[7:1]` vector selection changes (`4b`, `9874` cycles, `parity: true`). |
| [08_uart_sw0_4b_vs_8b_toggle.png](08_uart_sw0_4b_vs_8b_toggle.png) | Real USB-UART capture of `>>> SW0 flipped -> 4-bit (W4A4) mode! Sample #000 | True=STANDING | PL=STANDING | Cycles=9874 | Last4b=9874 Last8b=19106 | 0-DSP=1`. |
| [09_webserial_port_picker_com14.png](09_webserial_port_picker_com14.png) | Chrome WebSerial port picker on `https://ps4-judge-rag.vercel.app` detecting `Cypress-USB2UART-Ver1.0G (COM14)`. |
| [10_webserial_live_connected_com14.jpg](10_webserial_live_connected_com14.jpg) | Live WebSerial session connected to `COM14` displaying live PL cycles (`9874 cyc`) and ARM Global Timer metrics. |
| [11_zedboard_closeup_leds_done_power.jpg](11_zedboard_closeup_leds_done_power.jpg) | Close-up of live powered ZedBoard (`CH0A11217`): green `POWER`, blue `DONE`, red user LEDs `LD7` (`0-DSP48`), `LD6` (`DONE`), `LD4` (`OK`) lit, `VADJ=1V8` & `MIO` jumpers, `J14` USB-UART connected. |
| [12_vercel_live_hologram_terminal_ui.png](12_vercel_live_hologram_terminal_ui.png) | Deployed Vercel workbench (`https://ps4-judge-rag.vercel.app`): Kinetic Walking Hologram, `P=16` PL pipeline, ZedBoard LEDs/switches/AXI4-Lite register deck, and `95.4% cal.` readout. |
| [13_vercel_live_zedboard_connected_hologram.png](13_vercel_live_zedboard_connected_hologram.png) | Deployed Vercel workbench in connected ZedBoard mode: emerald Silicon Lock (`ZEDBOARD LIVE · SILICON PL LOCK`), `Walking Upstairs` ascending-stair Hologram, and `35.9x` measured speed readout. |
| [14_vercel_live_confidence_math_terminal.png](14_vercel_live_confidence_math_terminal.png) | Deployed Vercel Confidence Score Math breakdown (`P_cal = (1 - eps)*softmax(z/tau) + eps/6`, Margin `Δz=68`, `τ=11`, `ε=5.15%`, Shannon entropy) + interactive `ttyPS0` hardware terminal. |
| [15_zedboard_hil_50_of_50_pass_com14.png](15_zedboard_hil_50_of_50_pass_com14.png) | Historical 50-sample `COM14` HIL run PASS (`8b cyc=19106 PL=191.0us`, `4b cyc=9874 PL=98.7us`, `dsp=0` -> `reports/hil.json`; superseded as headline by `N=300` suite `18_zedboard_all_benchmarks_suite_clean_table_com14.png`). |
| [16_c_standalone_bench_300x2_pass.png](16_c_standalone_bench_300x2_pass.png) | Pure C standalone `-O2` benchmark (`sw/c_standalone_bench.c`, `N=300 x 50` reps): `0/300` mismatches (`W8A8 98.33%` `12.099 us`, `W4A4 97.67%` `9.920 us`). |
| [17_zedboard_all_benchmarks_suite_live_com14.png](17_zedboard_all_benchmarks_suite_live_com14.png) | Live `COM14` UART capture of Vitis `all_benchmarks_suite` (`BOOT.bin`, `N=300`): Just PS `232.6`/`232.8 us`, Just PL `191.0`/`98.7 us` (`19,106`/`9,874` cyc, `1.21x`/`2.35x`, `1.93x` 8b->4b), Whole System `196.7`/`104.3 us` (`1.18x`/`2.23x`), `300/300` match, `0-DSP48`. |
| [18_zedboard_all_benchmarks_suite_clean_table_com14.png](18_zedboard_all_benchmarks_suite_clean_table_com14.png) | Cropped clean `COM14` capture of `all_benchmarks_suite` (`N=300`, traceback trimmed; raw copy archived in `archive/history/`) showing `Conn Check` + full 3-column Just PS / Just PL / Whole System comparison table. |
| [capture_01_standing_4b_9874cyc.png](capture_01_standing_4b_9874cyc.png) | Capture 1 (Paper Fig. 8): **Standing (4)**, `SW[7:1]=0` (`#000`), `SW0=0` (`4b`, `9,874` cyc, `PREDICTION 0x000007C4`). |
| [capture_02_walking_downstairs_4b_9874cyc.png](capture_02_walking_downstairs_4b_9874cyc.png) | Capture 2 (Paper Fig. 10): **Walking Downstairs (2)**, `SW7 UP` (`#128`), `SW0=0` (`4b`, `9,874` cyc, `PREDICTION 0x000003A2`). |
| [capture_03_laying_4b_9874cyc.png](capture_03_laying_4b_9874cyc.png) | Capture 3 (Paper Fig. 12): **Laying (5)**, `SW6 UP` (`#064`), `SW0=0` (`4b`, `9,874` cyc, `PREDICTION 0x000007D5`). |
| [capture_04_walking_upstairs_8b_19106cyc.png](capture_04_walking_upstairs_8b_19106cyc.png) | Capture 4 (Paper Fig. 9): **Walking Upstairs (1)**, `SW7+SW4 UP` (`#144`), `SW0=1` (`8b`, `19,106` cyc, `PREDICTION 0x00015791`). |
| [capture_05_sitting_8b_19106cyc.png](capture_05_sitting_8b_19106cyc.png) | Capture 5 (Paper Fig. 11): **Sitting (3)**, `SW5 UP` (`#032`), `SW0=1` (`8b`, `19,106` cyc, `PREDICTION 0x00013DB3`). |
| [capture_06_walking_4b_9874cyc.png](capture_06_walking_4b_9874cyc.png) | Capture 6 (Paper Fig. 13): **Walking (0)**, `SW6+SW4 UP` (`#080`), `SW0=0` (`4b`, `9,874` cyc, `PREDICTION 0x00000480`). |
| [demo_sw0_live_toggle.mp4](demo_sw0_live_toggle.mp4) | Video demonstration toggling physical switches `SW[7:0]` on the powered ZedBoard and observing live LED + UART + WebSerial cycle updates (`9,874` vs `19,106`). |
| [hil_v1_raw_uncalibrated.json](hil_v1_raw_uncalibrated.json) | Raw `v1` JSON captured at `18:46:47` on `COM14` (`50/50` bit-exact PL predictions, `0` mismatches, `0` DSP48). **Honest audit note:** Vitis 2026.1's `xiltimer` expanded `COUNTS_PER_SECOND` (`XSLEEPTIMER_FREQ`) to `1,333,333,374` (`4x` larger than the actual `333.33 MHz` Cortex-A9 Global Timer clock), making raw `dma_pl_us` (`49.1 us`) and `arm_us` (`58.1 us`) `4x` too small while the PL hardware cycle counters (`19,106` & `9,874`) remained exact (`191.06 us` & `98.74 us`). We fixed `sw/main.c` to use explicit `PS4_GTIMER_HZ = (XPAR_CPU_CORE_CLOCK_FREQ_HZ / 2U)` so re-running `tools/hil_test.py` writes fully calibrated `reports/hil.json`. |

---

## 3. Re-Capture Command (Once Reflashed with Calibrated `BOOT.BIN` / `v2`)

1. Copy updated `release/BOOT.BIN` onto the FAT32 microSD card (or run `python sw/deploy_zedboard.py` over `J17 PROG`).
2. Plug USB into `J14 UART`, close any blocking serial terminal, and run:
   ```powershell
   cd "C:\Users\PRIYANRAJ J\.gemini\antigravity\scratch\ps4-bitserial"
   python tools/hil_test.py --samples 50
   make site-data test-site report
   ```
3. Commit `reports/hil.json` and any new board screenshot into `docs/board_evidence/`.
