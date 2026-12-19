# Architecture & Bit-Width Specification — PS 4 (Review 1 Deliverable)

**Problem Statement 4:** MAC-Free Bit-Serial Neural Computation Engine  
**Target:** Digilent ZedBoard (`xc7z020clg484-1`), 100 MHz PL (`FCLK_CLK0`), **0 DSP48E1 slices**, zero `*` operators on data signals.  
**Workload:** UCI HAR `561 -> 64 -> 6` MLP (FC1 + ReLU + FC2 + ArgMax) with runtime `SW0` switching between **4-bit fast mode (`W4A4`)** and **8-bit high-accuracy mode (`W8A8`)**.

---

## 1. System Block Diagram

Visual exports: [block_diagram.png](block_diagram.png) | [block_diagram.svg](block_diagram.svg) | [block_diagram.mmd](block_diagram.mmd)

```mermaid
flowchart LR
  subgraph PS["ARM Cortex-A9 Processing System (PS)"]
    DDR["DDR3 Memory<br/>Test Vectors + Weights"]
    CPU["ARM Bare-Metal C<br/>Control + SW Baseline + UART (115200)"]
    DMA["AXI-DMA IP<br/>MM2S Stream Engine"]
    GPIO["AXI GPIO<br/>SW0..SW7 / BTNs"]
  end

  subgraph PL["Zynq-7000 Programmable Logic (PL @ 100 MHz, 0 DSP48E1)"]
    subgraph M5["5. AXI4-Lite & Demo IF (axi_demo_if)"]
      REGS["Reg File: CTRL, STATUS, PRED,<br/>CYCLES, 4B/8B CYCLES,<br/>TOTAL/CORRECT, 0-DSP48 Flag"]
      LEDS["ZedBoard LD[7:0]"]
    end

    subgraph M3["3. Dynamic Precision Controller (precision_ctrl_fsm)"]
      SW0["SW0 Sync<br/>0: 4b (B=4) | 1: 8b (B=8)"]
      FSM["Layer/Tile Sequencer<br/>IDLE -> LOAD -> FC1 -> POST1 -> FC2 -> POST2 -> DONE"]
    end

    subgraph M1["1. Bit-Plane Serializer & BRAM Ctrl (bit_serial_serializer_bram)"]
      AXIS["AXI4-Stream Slave<br/>TVALID / TREADY / TLAST"]
      ABRAM["Act BRAM<br/>561 x 8b (Input) + 64 x 8b (Hidden)"]
      WBRAM["Weight BRAM<br/>8b: 2308x128b | 4b: 2308x64b"]
      SER["LSB-First Bit-Plane Mux<br/>b = 0..B-1 (Holds W fixed B cyc)"]
    end

    subgraph M2["2. MAC-Free PE Array (bit_serial_pe_array)"]
      PE["16 Parallel PEs (P=16)<br/>(* use_dsp = 'no' *), Zero *<br/>26-bit Signed Accumulators<br/>Add/Sub (W << b) on Sign Plane"]
    end

    subgraph M4["4. Post-Proc & ArgMax (post_proc_argmax)"]
      BIAS["26b Signed Bias Add"]
      RELU["ReLU (FC1 only)"]
      SHIFT["Arith Right Shift (>>> s)"]
      SAT["Saturate (8b/4b)"]
      ARGMAX["6-Class Hardware ArgMax"]
    end
  end

  DDR -->|HP0| DMA
  CPU -->|GP0 AXI4-Lite| REGS
  CPU -->|GP0 AXI4-Lite| DMA
  DMA -->|AXI4-Stream 32b| AXIS
  SW0 --> FSM
  REGS --> FSM
  FSM --> SER
  FSM --> PE
  FSM --> BIAS
  ABRAM --> SER
  WBRAM -->|16 x 8b weights| PE
  SER -->|x_bit, plane_b, sign_en| PE
  PE -->|16 x 26b acc| BIAS
  BIAS --> RELU --> SHIFT --> SAT
  SAT -->|FC1 h_q| ABRAM
  SAT -->|FC2 logits| ARGMAX
  ARGMAX -->|pred_class| REGS
  FSM -->|cycles, done| REGS
  REGS --> LEDS
```

---

## 2. Five Mandatory PL Modules & Bit-Width Table

| # | Module (`rtl/`) | Responsibility | Key Interfaces & Bit Widths | Memory / Resource Strategy |
|---|---|---|---|---|
| 1 | `bit_serial_serializer_bram.v` | Receives input features over AXI4-Stream (`TVALID`/`TREADY`/`TLAST` with backpressure); stores FC1/FC2 activations and weights; reads 16 weights once per input `i` and holds them constant for `B` bit-plane cycles while emitting `x_i[b]` LSB-first. | `s_axis_tdata[31:0]` (4 x 8b features/beat); `act_in_bram`: `561 x 8b` signed; `act_hid_bram`: `64 x 8b` unsigned; `w8_bram`: `2308 x 128b`; `w4_bram`: `2308 x 64b` (sign-extended to `128b`); `w_vec_out[127:0]`; `x_bit_out[0:0]`; `plane_idx[2:0]`; `sign_plane[0:0]` | `(* ram_style = "block" *)` on weight BRAMs; 1 weight BRAM read per `B` cycles (`B=4` or `B=8`). |
| 2 | `bit_serial_pe_array.v` | `P = 16` parallel MAC-free bit-serial PEs. Computes `acc[p] +/- (sext(w[p]) << plane_idx)` when `x_bit == 1`. Subtracts on sign plane (`plane_idx == B-1` in FC1); adds on all planes in unsigned FC2. | `w_vec_in[127:0]` (16 x `8b` signed); `shifted_w[15:0]` per PE (`8b << 7` fits in `16b` signed); `acc[15:0][25:0]` (`16 x 26b` signed, total `416b` bus) | `(* use_dsp = "no" *)` on every PE; **0 `*` operators**; LUT carry-chain add/sub only. |
| 3 | `precision_ctrl_fsm.v` | Synchronizes slide switch `SW0` (`2-FF` CDC synchronizer, plus optional AXI4-Lite override) and sequences `IDLE -> RX_STREAM -> FC1_COMPUTE -> FC1_POST -> FC2_COMPUTE -> FC2_POST -> DONE`. | `sw0_raw` (`0`: 4b, `1`: 8b); `active_mode` (`1b`); `num_planes[3:0]` (`4` or `8`); `layer_sel` (`0`: FC1, `1`: FC2); `tile_idx[1:0]` (`0..3`); `in_idx[9:0]` (`0..560`); `plane_idx[2:0]` (`0..7`); `cycle_count[31:0]` | Synchronous active-low reset (`aresetn`); deterministic cycle counter spanning compute & end-to-end latency. |
| 4 | `post_proc_argmax.v` | Processes 16 PE accumulators per tile sequentially (or 1 neuron/cycle over 16 cycles): adds `26b` signed bias, applies ReLU (FC1 only), arithmetic right-shifts (`$signed >>> shift`), saturates (`[0,255]` / `[0,15]` in FC1; `[-128,127]` / `[-8,7]` in FC2), writes `h_q` back to Hidden BRAM, and runs 6-class ArgMax on FC2 logits. | `acc_in[415:0]`; `bias_bram`: `80 x 26b` signed per mode (`8b` & `4b`); `shift[4:0]`; `relu_val[26:0]`; `h_q_out[7:0]`; `logit_out[7:0]`; `pred_class[2:0]`; `max_logit[7:0]` | Shared single post-processing datapath across all `P=16` PEs (`16` cycles per tile) saves LUTs while adding < 0.4% latency overhead. |
| 5 | `axi_demo_if.v` | AXI4-Lite slave register file for PS control & telemetry, tracks total/correct inference counts, latches separate last-4b and last-8b cycle counts, exposes `dsp48_zero_flag = 1`, and drives ZedBoard LEDs `LD[7:0]`. | `s_axi_*` (32-bit AXI4-Lite, 6-bit addr); regs: `0x00 CTRL`, `0x04 STATUS`, `0x08 PRED`, `0x0C CYCLE_LAST`, `0x10 TOTAL_CNT`, `0x14 CORRECT_CNT`, `0x18 CYCLE_4B_LAST`, `0x1C CYCLE_8B_LAST`, `0x20 CONFIG`; `leds[7:0]` | `LD[2:0]=pred_class`, `LD[3]=mode(8b=1)`, `LD[4]=match`, `LD[5]=busy`, `LD[6]=done_tgl`, `LD[7]=1 (0 DSP48)`. |

---

## 3. Worst-Case Accumulator Width Proof (26-bit Signed)

In **8-bit signed mode (`W8A8`)**, FC1 receives `N_in = 561` signed 8-bit activations `x_i in [-128, +127]` and signed 8-bit weights `w_{j,i} in [-128, +127]`.

- Worst-case single MAC product magnitude: `128 * 128 = 16,384` (`2^14`).
- Worst-case sum across all `561` inputs:
  `|sum_{i=0}^{560} x_i * w_{j,i}| <= 561 * 16,384 = 9,191,424`.
- Minimum signed two's-complement bit-width for `[-9,191,424, +9,191,424]`:
  `2^23 = 8,388,608 < 9,191,424 < 16,777,216 = 2^24` -> **25 bits signed** (`[-16,777,216, +16,777,215]`) is required purely for the dot product.
- Adding the Layer-1 signed bias `b_{1,j}` (and guarding intermediate unsigned/signed bit-plane accumulation trajectories):
  Using **26 bits signed** (`[-33,554,432, +33,554,431]`) provides `> 3.6x` headroom over the worst-case MAC bound and is explicitly asserted on every training/test sample in `golden/bitserial_ref.py`.

---

## 4. Cycle Count Formula & 4-bit vs. 8-bit Latency Ratio

For `P = 16` parallel PEs, `N_in` inputs, `N_out` output neurons, and `B` bit planes:

$$\text{Compute Cycles} = \left\lceil \frac{N_{\text{out}}}{P} \right\rceil \times N_{\text{in}} \times B$$

- **FC1 (`561 -> 64`, `P = 16`):** `ceil(64 / 16) = 4` tiles -> `4 * 561 * B = 2,244 * B` cycles
- **FC2 (`64 -> 6`, `P = 16`):** `ceil(6 / 16) = 1` tile -> `1 * 64 * B = 64 * B` cycles
- **Total Bit-Serial Compute Cycles:** `2,308 * B` (`18,464` in 8b; `9,232` in 4b)
- **Total End-to-End Inference Cycles (first accepted AXI4-Stream beat -> `done_pulse`, zero-stall AXIS):**
  `562` (141-beat RX + FSM handover) + `5` (prefetch) + `2,308 * B` (compute) + `75` (FC2 post + drain)
  - **8-bit mode (`SW0 = 1, B = 8`):** **`19,106` cycles (`191.06 us` @ 100 MHz)**
  - **4-bit mode (`SW0 = 0, B = 4`):** **`9,874` cycles (`98.74 us` @ 100 MHz)**
  - **Latency reduction (8b -> 4b):** **`1.935x` end-to-end (first AXIS beat -> `done_pulse`); `1.991x` compute+post (cached BRAM rerun); `2.000x` pure compute**
  *(Cached BRAM `rerun_pulse` skips the 562 RX cycles -> `18,544` / `9,312` cycles; see `docs/CYCLE_COUNT.md`.)*

---

## 5. PS–PL Partition & Team Task Split

### PS–PL Boundary
| Domain | Responsibilities |
|---|---|
| **ARM Cortex-A9 PS** | Load quantized UCI HAR test vectors from DDR3 (`model_data.h` / UART); configure AXI-DMA MM2S transfers; write/read AXI4-Lite control/telemetry registers; run unaccelerated ARM C integer MLP baseline timed with Cortex-A9 Global Timer; render live UART dashboard (115200 8N1). |
| **Zynq-7000 PL (100 MHz)** | Execute **all 5 core modules**: AXI-Stream RX + BRAM weight/activation controllers + LSB-first serializer, 16-PE MAC-free bit-serial shift-and-add/sub array, `SW0` dynamic precision FSM, bias/ReLU/shift/saturate/ArgMax post-processing, and AXI4-Lite + `LD[7:0]` demo interface. |

### 2-Member Team Split (`PRIYANRAJ J — CCE25020` & `MAHADEVAN MS — CCE25004`) Across 3 Workstreams
| Workstream & Owner | Ownership | Deliverables |
|---|---|---|
| **Workstream 1: PRIYANRAJ J (`CCE25020`) — ML & PS Software** | Dataset prep, float + power-of-two QAT (`W8A8` / `W4A4`), exact bit-serial Python reference, `sw/model_data.h`, bare-metal C driver + ARM C baseline + UART UI | `golden/*`, `sw/*`, PL-vs-ARM benchmark plots |
| **Workstream 2: MAHADEVAN MS (`CCE25004`) — RTL 1–4 & Verification** | Modules 1–4 (`serializer_bram`, `pe_array`, `precision_ctrl_fsm`, `post_proc_argmax`), zero-DSP MAC baseline ref, self-checking unit + 2,947-sample system testbenches & VCDs | `rtl/*`, `tb/*`, simulation & Yosys DSP=0 logs |
| **Workstream 3: Joint (`CCE25020` + `CCE25004`) — Mod 5, Vivado SoC & Demo** | Module 5 (`axi_demo_if`), `ps4_bitserial_top`, Vivado block design (PS7 + AXI-DMA + GPIO + custom IP), official Digilent XDC, 100 MHz timing closure, live ZedBoard demo & PPT decks | `vivado/*`, `reports/*`, `docs/*.pptx`, live demo |

---

## 6. Module 5 AXI4-Lite Slave Register Map (`axi_demo_if.v`, Base `0x4000_0000`)

| Offset | Register Name | Width | Access | Bit Fields & Functional Description |
|---|---|---|---|---|
| `0x00` | `CTRL` | 32b | R/W | `[0]` `rerun_pulse`, `[1]` `sw_override_en`, `[2]` `sw_override_mode` (`1=8b, 0=4b`), `[3]` clear counters, `[6:4]` `expected_label`, `[7]` `expected_valid`; any write clears `done_sticky` |
| `0x04` | `STATUS` | 32b | RO | `[0]` `busy`, `[1]` `done_sticky`, `[2]` `active_mode` (`1=8b, 0=4b`), `[3]` `sw0_live`, **`[4]` `dsp48_zero_flag = 1'b1`**, `[7:5]` `pred_class`, `[8]` `match_flag`, `[31:16]` magic `0x5053` (`"PS"`) |
| `0x08` | `PREDICTION` | 32b | RO | `[2:0]` `pred_class` (`0..5`), `[6:4]` `expected_label`, `[7]` `match_flag`, `[15:8]` signed `max_logit`, `[16]` `active_mode` |
| `0x0C` | `CYCLE_COUNT` | 32b | RO | Inference clock cycle counter (`@ 100 MHz`) latched on `done_pulse` |
| `0x10` | `TOTAL_COUNT` | 32b | RO | Total hardware inferences completed since counter reset |
| `0x14` | `CORRECT_COUNT` | 32b | RO | Total hardware inferences matching `expected_label` (`expected_valid=1`) |
| `0x18` | `CYC_4B_LAST` | 32b | RO | Last recorded full inference cycle count in **4-bit mode** (`9,874` cycles = `98.74 us`, zero-stall) |
| `0x1C` | `CYC_8B_LAST` | 32b | RO | Last recorded full inference cycle count in **8-bit mode** (`19,106` cycles = `191.06 us`, zero-stall) |
| `0x20` | `CONFIG_META` | 32b | RO | `[9:0]` live `rx_byte_cnt` (note: stale RTL header comment in `rtl/axi_demo_if.v:14` says `10'd16`, actual line 203 returns live `rx_byte_cnt`), `[14:10]` `shift1_8b`, `[19:15]` `shift2_8b`, `[24:20]` `shift1_4b`, `[29:25]` `shift2_4b` |

On-board ZedBoard LEDs (`LD[7:0]`): `LD[2:0] = pred_class`, `LD[3] = active_mode`, `LD[4] = match_flag`, `LD[5] = busy`, `LD[6] = done_toggle`, `LD[7] = 1` (0-DSP48 active indicator).

---

## 7. Memory Budget (vs. 140 BRAM36 Available) & Logic Estimate vs. Post-Impl

### Block RAM Budget (`xc7z020clg484-1` has `140` x `36 Kb` BRAM tiles)
| Memory Array | Logical Dimensions | Capacity (bits) | Physical Mapping (`ps4_core_0` Post-Impl) |
|---|---|---|---|
| `w8_mem` (W8A8 tiled weights) | `2,308 x 128b` | `295,424` bits | Shared/mapped across `128b`-wide BRAMs |
| `w4_mem` (W4A4 tiled weights) | `2,308 x 64b` | `147,712` bits | Mapped cleanly in `64b`-wide BRAMs |
| `act_in_mem` + `act_hid_mem` (FC1 input + hidden buffers) | `561 x 8b` + `64 x 8b` | `5,000` bits | `RAMB18` blocks (`act_hid_mem` inferred as `RAMB18E1`; note OOC SDF `$hold` caveat in `docs/07_VERIFICATION.md`) |
| **Total PL Core BRAM (`ps4_core_0`)** | **Weight + Activation ROM/RAM** | **`448,136` bits (~54.7 KB)** | **`22 RAMB36 + 3 RAMB18` (`23.5` tiles, plus `1` `RAMB36` FIFO in `axi_dma_0` = `24.5 / 140 = 17.50%`)** |

### Logic Utilization: Initial Review-1 Estimate vs. Vivado Post-Impl
- **Early Estimate (for PE16 + BRAM FSM + AXI4-Lite):** ~1,500–2,500 Slice LUTs (~3–5%), ~800–1,000 FFs (<1%), **0 DSP48E1**.
- **Measured (`reports/utilization.rpt`, `reports/vivado_impl_util_hier.rpt`, `reports/timing_summary.rpt`, Full SoC w/ PS7 + AXI-DMA + AXI-GPIO + `ps4_core_0`):** **`2,879 / 53,200` Slice LUTs (`5.41%`)** (`ps4_core_0`: `1,376` LUTs, `802` FFs), `2,701 / 106,400` FFs (`2.54%`), **`24.5 / 140` BRAM36 (`17.50%`)**, **`0 / 220` DSP48E1 (`0.00%`)**, **`0` Latches**, `WNS = +1.413 ns`, `TNS = 0.0 ns`, `WHS = +0.030 ns` @ `100 MHz` (`116.46 MHz` Fmax).

---

## 8. Design Decisions & Key Risks
- **Why bit-serial shift-and-add over parallel MACs?** Parallel `8b x 8b` multipliers across 16 PEs consume either 16 forbidden `DSP48E1` slices or `1,537` Slice LUTs (`2.66x` higher PE LUTs) and `0.021 W` dynamic power (`3.00x` higher dynamic power) in Vivado OOC. Bit-serial computes one plane per cycle using `578` LUTs across all 16 PEs, reads weights from BRAM only once per `B` cycles, and scales speed deterministically with bit-width (`1.935x` end-to-end; `1.991x` compute+post; `2.000x` pure compute).
- **How 0-DSP48 is guaranteed by construction:** Zero `*` operators exist anywhere in the 5 PL modules (all index addressing uses shift-add LUT arithmetic or `case` muxes); every adder/accumulator carries `(* use_dsp = "no" *)`; both Yosys `synth_xilinx` and Vivado post-synth/post-impl Tcl gates fail automatically if `DSP48E1 != 0`.
- **4-bit accuracy risk & mitigation:** Naive post-training 4-bit quantization degrades UCI HAR logits; power-of-two QAT with Straight-Through Estimators (`STE`), symmetric signed `x_shift=3`, and explicit outlier tuning reaches **`95.22%`** test accuracy (`2806/2947`), exceeding the float32 baseline (`94.67%`) with `0` RTL-vs-Python mismatches.
