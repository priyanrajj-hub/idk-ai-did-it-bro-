# Hardware Architecture — PS 4: MAC-Free Bit-Serial Neural Computation Engine

> **What is this file?** A plain-English reference for our 5 Programmable Logic (PL) hardware modules, signal bit widths, Block RAM budget, cycle count formula, and AXI4-Lite register map.

---

## 1. System Overview & Block Diagram

Visual system diagram: [docs/block_diagram.png](block_diagram.png) (also [block_diagram.svg](block_diagram.svg)).

- **Target Device:** Digilent ZedBoard (`xc7z020clg484-1` **SoC** [`System on Chip`]).
- **Single PL Clock:** `100.00 MHz` (`FCLK_CLK0` from Zynq **PS7** [`Processing System 7`]) with synchronous active-low reset (`rst_n` / `aresetn`).
- **Workload:** **UCI HAR** (`University of California Irvine Human Activity Recognition`) **MLP** (`Multi-Layer Perceptron`): `561` input features -> `64` **ReLU** (`Rectified Linear Unit`) hidden neurons -> `6` output activity classes via **ArgMax** (`Argument of the Maximum`).
- **Zero Multipliers:** Zero **DSP48E1** (`Digital Signal Processing 48-bit`) slices and zero Verilog `*` operators anywhere inside the 5 **PL** (`Programmable Logic`) modules (`rtl/*.v`).

---

## 2. The Five Mandatory PL Modules (`rtl/ps4_bitserial_top.v`)

1. **Module 1 — Bit-Plane Serializer & BRAM Controller (`rtl/bit_serial_serializer_bram.v`):**
   Receives `32-bit` **AXI4-Stream** (`Advanced eXtensible Interface 4 Stream`) packets (`4` x `8-bit` features per beat) from **AXI-DMA** (`Direct Memory Access`) using full `TVALID`/`TREADY`/`TLAST` handshaking and backpressure. Stores inputs (`561 x 8b`), hidden values (`64 x 8b`), and tiled weights in **BRAM** (`Block Random-Access Memory`), reads 16 parallel weights once per input `i`, holds them fixed for `B` cycles, and emits activation bits `x_i[b]` **LSB**-first (`Least Significant Bit`).
2. **Module 2 — MAC-Free Bit-Serial PE Array (`rtl/bit_serial_pe_array.v`):**
   Contains `P = 16` parallel **PEs** (`Processing Elements`), each tagged with `(* use_dsp = "no" *)`. On every cycle where `x_bit == 1`, each PE computes `acc[p] +/- (sext(w[p]) << plane_idx)`. It subtracts on the signed **MSB** (`Most Significant Bit`) **sign plane** during Layer 1 (`FC1`), and adds all planes during unsigned post-ReLU Layer 2 (`FC2`).
3. **Module 3 — Dynamic Precision Controller (`rtl/precision_ctrl_fsm.v`):**
   Synchronizes the mechanical slide switch **`SW0`** (`Slide Switch 0`, pin `F22`) through a 2-flip-flop (`2-FF`) **CDC** (`Clock Domain Crossing`) synchronizer (plus optional **AXI4-Lite** software override) and runs the **FSM** (`Finite State Machine`): `ST_IDLE -> ST_PREFETCH -> ST_COMPUTE -> ST_POST -> ST_POST_DRAIN -> ST_DONE`. Latches `active_mode` (`1 = 8-bit`, `0 = 4-bit`) at inference start so toggling `SW0` mid-run never corrupts an in-flight vector.
4. **Module 4 — Post-Processing & Hardware ArgMax (`rtl/post_proc_argmax.v`):**
   A balanced 2-stage pipeline across the 16 PE outputs (`1` neuron per cycle): Stage 1 adds the `26-bit` signed bias (`27-bit` sum); Stage 2 applies ReLU (FC1 only), arithmetic right-shift (`>>> shift`), saturation (`[0,255]`/`[0,15]` for FC1; `[-128,127]`/`[-8,7]` for FC2), hidden BRAM writeback, and sequential 6-class ArgMax (`>` tie-break keeps lowest class index).
5. **Module 5 — AXI4-Lite & ZedBoard Demo Interface (`rtl/axi_demo_if.v`):**
   Implements a 9-register `32-bit` AXI4-Lite slave (`0x4000_0000`), tracks total/correct predictions, latches separate `4-bit` and `8-bit` cycle counts, exposes `dsp48_zero_flag = 1`, and drives ZedBoard **LEDs** (`Light-Emitting Diodes`) `LD[7:0]`.

---

## 3. Signal Bit-Width Table (Verified Against `rtl/*.v`)

| Signal / Memory | Bit Width | Signed? | Why This Exact Width? |
|---|---|---|---|
| `s_axis_tdata` | `32` bits | Packed (`4 x 8b` signed) | Carries 4 input bytes per AXI4-Stream beat (`561` features = `141` beats) |
| `act_in_mem` | `561 x 8` bits | Signed (`8b` or sext `4b`) | Stores one full UCI HAR input vector in BRAM (`561` entries) |
| `act_hid_mem` | `64 x 8` bits | Unsigned (`[0..255]` / `[0..15]`) | Stores post-ReLU FC1 hidden outputs in distributed LUTRAM |
| `w8_mem` | `2,308 x 128` bits | `16 x 8b` signed | Feeds all `16` PEs in one BRAM read (`4*561 + 64 = 2,308` words) |
| `w4_mem` | `2,308 x 64` bits | `16 x 4b` signed | Packs 4-bit weights tightly; sign-extended to `8b` lanes when `mode_8b = 0` |
| `w_vec` (`w_vec_out`) | `128` bits | `16 x 8b` signed | Parallel weight vector held constant across `B` bit-plane cycles |
| `x_bit` (`x_bit_out`) | `1` bit | Unsigned bit slice | Current LSB-first bit `act[plane_idx]` fed to all 16 PEs |
| `plane_idx` | `3` bits | Unsigned (`0..7`) | Drives left-shift mux `0..7` (`0..3` in 4b mode, `0..7` in 8b mode) |
| `sign_plane` | `1` bit | Flag | `1` only on `plane_idx == B-1` during signed FC1; triggers subtract |
| `acc_reg` / `acc_bus` | `26` bits / PE (`416b` bus) | Signed (`[-33.55M, +33.55M]`) | Overflow-free for worst-case `561 * 128 * 128 = 9,191,424` plus bias |
| `sum_wide` / `sum_reg` | `27` bits | Signed | Prevents overflow when adding `26b` accumulator + `26b` signed bias |
| `hid_wr_data` | `8` bits | Unsigned | Clamped FC1 output (`[0, 255]` in 8b, `[0, 15]` in 4b) |
| `max_logit` | `8` bits | Signed | Saturated FC2 winning score (`[-128, 127]` in 8b, `[-8, 7]` in 4b) |
| `pred_class` | `3` bits | Unsigned (`0..5`) | Winning UCI HAR activity index (`0..5`) |
| `cycle_count` | `32` bits | Unsigned | Exact `100 MHz` compute + post-proc cycle count per inference |
| `leds` (`LD[7:0]`) | `8` bits | Bitfield | `[2:0]=pred`, `[3]=mode(8b=1)`, `[4]=match`, `[5]=busy`, `[6]=done_tgl`, `[7]=1(0-DSP)` |

---

## 4. BRAM Budget vs. 140 Available Tiles (`XC7Z020`)

The Zynq-7000 `XC7Z020` has **`140` x `36 Kb` BRAM tiles** (`4,900 Kb` total).

| Memory Array | Logical Size | Capacity (Bits) | Physical Mapping (`reports/vivado_impl_util_hier.rpt`) |
|---|---|---|---|
| `w8_mem` (8-bit tiled weights) | `2,308 x 128b` | `295,424` bits | Block RAM inside `u_serializer_bram` |
| `w4_mem` (4-bit tiled weights) | `2,308 x 64b` | `147,712` bits | Block RAM inside `u_serializer_bram` |
| `act_in_mem` (FC1 input buffer) | `561 x 8b` | `4,488` bits | Block RAM inside `u_serializer_bram` (`act_hid_mem` uses `12` LUTRAMs) |
| **Subtotal (`ps4_core_0`)** | **Weight + Input BRAMs** | **`447,624` bits (`~54.6 KB`)** | **`22 RAMB36 + 2 RAMB18` (`23` BRAM36-eq tiles)** |
| `axi_dma_0` MM2S FIFO | Stream DataMover buffer | `1` tile | **`1 RAMB36`** |
| **Full SoC Total** | **`ps4_system_wrapper`** | — | **`24 / 140` BRAM36 tiles (`17.14%`)** |

*(Standalone Yosys `synth_xilinx` cross-check in `reports/yosys_synth_summary.json` maps `ps4_bitserial_top` to `9 RAMB36 + 10 RAMB18` [`14` BRAM36-eq].)*

---

## 5. Cycle Count Formula (`18,544` vs `9,312` Cycles)

With `P = 16` parallel PEs and `B` bit-planes (`B = 8` for 8-bit, `B = 4` for 4-bit):

$$\text{Compute Cycles} = \left(\left\lceil \frac{64}{16} \right\rceil \times 561 + \left\lceil \frac{6}{16} \right\rceil \times 64\right) \times B = (4 \times 561 + 1 \times 64) \times B = 2{,}308 \times B$$

Inside `rtl/precision_ctrl_fsm.v`, each tile also incurs deterministic FSM overheads:
- **4 FC1 tiles:** each has `1` `ST_PREFETCH` + `16` `ST_POST` + `1` `ST_POST_DRAIN` = `18` cycles (`4 * 18 = 72` cycles).
- **1 FC2 tile:** `1` `ST_PREFETCH` + `6` `ST_POST` + `1` `ST_POST_DRAIN` = `8` cycles.
- **Total overhead:** `72 + 8 = 80` cycles. Total cycles = **`2,308 * B + 80`**:

| Precision Mode | `SW0` | Planes (`B`) | Pure Compute (`2,308 * B`) | Total Measured RTL Cycles | Latency @ `100 MHz` | Speedup |
|---|---|---:|---:|---:|---:|---:|
| **8-bit (`W8A8`)** | `1` | `8` | `18,464` | **`18,544`** | **`185.44 us`** | `1.000x` |
| **4-bit (`W4A4`)** | `0` | `4` | `9,232` | **`9,312`** | **`93.12 us`** | **`1.991x`** |

*(AXI4-Stream RX input loading takes `141` `32-bit` beats = `561` feature bytes unpacked over `>= 561` cycles [`>= 5.61 us`], excluded from compute `cycle_count`.)*

---

## 6. Verified AXI4-Lite Register Map (`rtl/axi_demo_if.v`, Base `0x4000_0000`)

| Offset | Register | Access | Bit Fields (`[31:0]`) |
|---|---|---|---|
| `0x00` | `CTRL` | R/W | `[0]` `rerun_pulse` (WO), `[1]` `sw_override_en`, `[2]` `sw_override_mode` (`1=8b, 0=4b`), `[3]` `clr_stats_pulse` (WO), `[6:4]` `expected_label`, `[7]` `expected_valid` (any write clears `done_sticky`) |
| `0x04` | `STATUS` | RO | `[0]` `busy`, `[1]` `done_sticky`, `[2]` `active_mode`, `[3]` `sw0_live`, **`[4]` `dsp48_zero_flag` (hardwired `1`)**, `[7:5]` `pred_class`, `[8]` `match_flag`, `[31:16]` magic **`0x5053`** (`"PS"`) |
| `0x08` | `PREDICTION` | RO | `[2:0]` `pred_class` (`0..5`), `[3]` `0`, `[6:4]` `expected_label`, `[7]` `match_flag`, `[15:8]` signed `max_logit`, `[16]` `active_mode` |
| `0x0C` | `CYCLE_COUNT` | RO | Latest inference cycle count (`18,544` for 8b, `9,312` for 4b) |
| `0x10` | `TOTAL_COUNT` | RO | Total inferences completed since last counter reset |
| `0x14` | `CORRECT_COUNT` | RO | Total inferences where `pred_class == expected_label` (`expected_valid=1`) |
| `0x18` | `CYCLE_4B_LAST` | RO | Most recent 4-bit mode cycle count (`9,312`) |
| `0x1C` | `CYCLE_8B_LAST` | RO | Most recent 8-bit mode cycle count (`18,544`) |
| `0x20` | `CONFIG_META` | RO | `[9:0]` `rx_byte_cnt` (`561`), `[14:10]` `shift1_8b` (`11`), `[19:15]` `shift2_8b` (`7`), `[24:20]` `shift1_4b` (`7`), `[29:25]` `shift2_4b` (`3`) |
