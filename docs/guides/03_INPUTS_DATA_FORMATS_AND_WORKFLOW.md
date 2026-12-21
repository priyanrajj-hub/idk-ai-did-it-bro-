# 03 · Inputs, Data Formats, End-to-End Workflow & Outputs

This file answers **"Where do the inputs come from, what exact format is transferred at every hop, which module handles it, and how are outputs formatted?"** (Matching [`reports/PS4_ZedRush_Final_Report.pdf`](../../reports/PS4_ZedRush_Final_Report.pdf).)

---

## 1. Where the Inputs Come From

The classifier takes **one 561-feature motion vector** from the **UCI Human Activity Recognition (HAR)** test set (`2,947` vectors, standardized smartphone accelerometer + gyroscope statistics), quantized offline by `golden/run_golden.py` and embedded in DDR3 via [`sw/model_data.h`](../../sw/model_data.h) (both 8-bit and 4-bit versions).

Inputs can be triggered in **3 ways** on the ZedBoard:
1. **Physical Slide Switches (live demo):** `SW[7:1]` selects sample index `2 × SW[7:1]`, and `SW0` picks precision (`0` = 4-bit, `1` = 8-bit).
2. **Physical Pushbuttons:** `BTNL`/`BTNU` = previous/next sample, `BTND` = compare 8b vs 4b, `BTNC` = 50-sample burst, `BTNR` = 300-sample sweep.
3. **USB-UART (`J14`, `115200 8N1`) Commands** from WebSerial or Python ([`tools/hil_test.py`](../../tools/hil_test.py)): `PING`, `status`, `regs`, `set mode <0|1|sw0>`, `infer idx <i> [mode]`, `infer features <mode> <y> <561 ints>`, `BOTH <i>`, `burst <n> [mode]`, `sweep [mode]`.

> **Software-only illustration:** The Vercel web app also includes a phone-motion **128 × 6 raw IMU → 561 features** converter (`361` zero-phase `0.3 Hz` Butterworth + spectral/correlation/AR/angle features). It is **not** wired into the ZedBoard path (Rule 6 forbids external sensors on the board demo). Validated on 12 real UCI HAR samples: `91.67%` 8-bit (`11/12`) / `83.33%` 4-bit (`10/12`), `mean_abs_error = 0.05335`, `max_abs_error = 1.8121`, `RMSE = 0.11731`, Pearson `r = 0.9732` ([`reports/imu_validation.json`](../../reports/imu_validation.json)).

---

## 2. Data Types & Bit Widths at Every Pipeline Stage

| Stage | Format & Size | Notes |
|---|---|---|
| Raw UCI HAR feature | `561` float32 values (standardized) | Time- and frequency-domain motion features |
| Quantized input (8-bit mode) | `561 × int8`, two's complement (`-128..127`) | `x_shift_scale = 7` |
| Quantized input (4-bit mode) | `561 × int4` (`-8..7`), sign-extended to `int8` | `x_shift_scale = 3` |
| **AXI-DMA** MM2S buffer | **`564` bytes** = `561` features + `3` zero-pad = `141 × 32b` beats | Little-endian; 64-byte aligned in DDR3; `TLAST` on beat `140` |
| Weights in PL **BRAM** | 8-bit: `2,308 × 128b`; 4-bit: `2,308 × 64b` | `16` weights/word, initialized from `.mem` files |
| PE Accumulator (`16` PEs) | **`26-bit` signed** per PE | Worst case `561 × 128 × 128 = 9,191,424 < 2²⁵`; observed max `337,081` |
| Hidden activations (`h1`) | `64 × uint8` (after **ReLU**, shift, saturate) | `[0, 255]` (8b) / `[0, 15]` (4b); written back into M1 hidden memory |
| Output logits | `6 × int8` signed | `[-128, 127]` (8b) / `[-8, 7]` (4b) |
| Predicted class | **`3-bit` unsigned (`0..5`)** | Lowest index breaks exact ArgMax ties |

---

## 3. Step-by-Step Inference Workflow (PS + PL)

1. **PS (`sw/main.c`):** Reads `SW[7:0]` / UART command and picks vector `i`.
2. **PS:** Copies `561` quantized bytes + `3` zero-pad bytes into 64-byte-aligned `dma_tx_buf[564]` and calls `Xil_DCacheFlushRange`.
3. **PS → PL (`axi_dma_0` @ `0x4040_0000`):** Streams `141 × 32-bit` **AXI4-Stream** words with `TVALID`/`TREADY`/`TLAST` handshaking.
4. **PL M1 (`bit_serial_serializer_bram.v`):** Unpacks bytes into `act_in_mem[561]`, then outputs 1 activation bit per clock (**LSB-first**).
5. **PL M2 (`bit_serial_pe_array.v`):** `16` PEs conditionally add/subtract `sext(w) << plane_idx` into `26-bit` accumulators (`4` tiles of `16` neurons for FC1; `1` tile for FC2).
6. **PL M4 (`post_proc_argmax.v`):** Adds 26b bias, applies ReLU (FC1), arithmetic right-shifts (`>>>`), saturates, writes `h1[64]` back, then processes the 6 FC2 outputs.
7. **PL M4 ArgMax:** Outputs winning `3-bit` class code (`0..5`).
8. **PL M5 (`axi_demo_if.v` @ `0x4000_0000`):** Latches `PREDICTION`, `CYCLE_COUNT`, `TOTAL_COUNT`, `CORRECT_COUNT`, `CYC_4B_LAST`, `CYC_8B_LAST`, and drives `LD[7:0]`.
9. **PS → Laptop:** Reads registers, runs plain `-O2` ARM C baseline on the same vector for timing, and prints one `@JSON` line over `J14` USB-UART (`115200 8N1`).

---

## 4. Outputs: LEDs, AXI4-Lite Register Map & UART `@JSON`

### ZedBoard Class Codes (`LD2 LD1 LD0`)
| Code | Activity | `LD2` | `LD1` | `LD0` | Full LED Meaning |
|---|---|---|---|---|---|
| `0` | Walking | `0` | `0` | `0` | `LD7` = **0-DSP48 flag** (always `1`) |
| `1` | Walking Upstairs | `0` | `0` | `1` | `LD6` = `DONE` toggle |
| `2` | Walking Downstairs | `0` | `1` | `0` | `LD5` = `BUSY` |
| `3` | Sitting | `0` | `1` | `1` | `LD4` = `OK` (prediction == expected label) |
| `4` | Standing | `1` | `0` | `0` | `LD3` = Active mode (`1` = 8-bit, `0` = 4-bit) |
| `5` | Laying | `1` | `0` | `1` | `LD[2:0]` = Predicted class (`0..5`) |

### AXI4-Lite Register Map (`0x4000_0000`, Module 5)
| Offset | Register | R/W | Description |
|---|---|---|---|
| `0x00` | `CTRL` | R/W | `[0]` rerun pulse, `[1]` override enable, `[2]` override mode (`1`=8b), `[3]` clear counters, `[6:4]` expected label, `[7]` expected valid |
| `0x04` | `STATUS` | RO | `[0]` busy, `[1]` done, `[2]` active mode, `[3]` live `SW0`, `[4]` **0-DSP48 flag (`1`)**, `[7:5]` class, `[8]` match, `[31:16]` magic `0x5053` |
| `0x08` | `PREDICTION` | RO | `[2:0]` class, `[6:4]` expected label, `[7]` match, `[15:8]` signed max logit, `[16]` active mode |
| `0x0C` | `CYCLE_COUNT` | RO | Last inference cycles @ `100 MHz` (`19,106` or `9,874`) |
| `0x10` / `0x14` | `TOTAL` / `CORRECT` | RO | Cumulative inferences / matches since reset |
| `0x18` / `0x1C` | `CYC_4B_LAST` / `CYC_8B_LAST` | RO | Last 4-bit / 8-bit cycle count |
| `0x20` | `CONFIG_META` | RO | Packed shifts & `PE = 16`, `ACC = 26b`, `DSP = 0` |

Full wire protocol & HIL script: [`tools/hil_test.py`](../../tools/hil_test.py) (`--samples 300`, `115200 8N1`).
