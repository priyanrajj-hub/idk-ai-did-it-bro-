# 02 · System Architecture & 5 Core PL Modules

This design runs a **561 → 64 (ReLU) → 6 Multi-Layer Perceptron (MLP)** on the Digilent ZedBoard (`xc7z020clg484-1`) at **`100 MHz`** inside **Programmable Logic (PL)** with **`0 / 220` DSP48E1 slices** and **zero `*` hardware multipliers**. Slide switch **`SW0`** switches dynamically between **8-bit (`W8A8`)** and **4-bit (`W4A4`)** precision with no bitstream reload.

![PS 4 System Architecture Block Diagram](../block_diagram.png)

### Live Vivado 2026.1 Block Design (`ps4_system`)
![Vivado 2026.1 Block Design with ps4_core_0, Zynq PS7, AXI-DMA, SmartConnect and AXI GPIO](../screenshots/15_vivado_block_design_ps4_system.png)

---

## The 5 Mandatory PL Modules (`rtl/`)

Top-level wrapper: [`rtl/ps4_bitserial_top.v`](../../rtl/ps4_bitserial_top.v) (packaged Vivado IP: [`vivado/tcl/package_ip.tcl`](../../vivado/tcl/package_ip.tcl)).

| Module | RTL File | Responsibility | Interfaces & Key Bit Widths |
|---|---|---|---|
| **M1** · Bit-Plane Serializer + BRAM Controller | [`rtl/bit_serial_serializer_bram.v`](../../rtl/bit_serial_serializer_bram.v) | Unpacks 32-bit **AXI4-Stream** beats into input activation **BRAM** (`561 × 8b`); holds each 16-weight word stable across all `B` bit-plane cycles (`B`× fewer BRAM reads); emits 1-bit **LSB-first** plane stream | `s_axis_tdata[31:0]`, `tvalid`/`tready`/`tlast`; `w8_mem` (`2,308 × 128b`), `w4_mem` (`2,308 × 64b`); `x_bit_out[0]`, `w_vec_out[127:0]` |
| **M2** · MAC-Free Bit-Serial PE Array | [`rtl/bit_serial_pe_array.v`](../../rtl/bit_serial_pe_array.v) | `P = 16` parallel **Processing Elements (PEs)** computing `acc[p] <= acc[p] ± (sext(w[p]) << plane_idx)` when `x_bit == 1`. Subtracts on MSB `sign_plane` for signed FC1 inputs; adds all planes for unsigned post-ReLU FC2 | `x_bit` (`1b`), `w_vec_in[127:0]` (`16 × 8b`), `plane_idx[2:0]`, `sign_plane` (`1b`), **`16 × 26b` signed accumulators** (`acc_out[415:0]`), `(* use_dsp = "no" *)` |
| **M3** · Dynamic Precision Controller FSM | [`rtl/precision_ctrl_fsm.v`](../../rtl/precision_ctrl_fsm.v) | 2-FF synchronizer on physical **`SW0`** (`0` = 4-bit, `1` = 8-bit) + optional AXI override; latches mode **only at start of inference**; sequences FC1 (`4` tiles × `561`) → Post → FC2 (`1` tile × `64`) → ArgMax; counts end-to-end cycles | `sw0_raw` (`1b`), `active_mode` (`1b`), `layer_sel` (`1b`), `tile_idx[1:0]`, `in_idx_next[9:0]`, `plane_idx[2:0]`, `cycle_count[31:0]` |
| **M4** · Post-Processing + Hardware ArgMax | [`rtl/post_proc_argmax.v`](../../rtl/post_proc_argmax.v) | 2-stage pipelined datapath: 26-bit signed bias add → **ReLU** (FC1 only) → power-of-two arithmetic right-shift (`>>>`) → saturate (`[0,255]` / `[0,15]` hidden; `[-128,127]` / `[-8,7]` logits) → hidden writeback → 6-class **ArgMax** (lowest index wins ties) | `acc_in[415:0]`, `bias_8b`/`bias_4b` (`80 × 26b`), `shifts_mem` (`4 × 5b`), `hid_wr_data[7:0]`, `pred_class[2:0]`, `max_logit[7:0]` |
| **M5** · Live Demo AXI4-Lite & LED Interface | [`rtl/axi_demo_if.v`](../../rtl/axi_demo_if.v) | Exposes 9-register **AXI4-Lite** slave (`0x4000_0000`, offsets `0x00..0x20`) with skewed AW/W handshake support, `0-DSP48` flag (`STATUS[4] = 1`), cumulative accuracy counters, last 4b/8b cycle registers, and drives ZedBoard LEDs `LD[7:0]` | `s_axi_*` (`32b` data, `6b` addr), `leds[7:0]` (`LD7=0DSP`, `LD6=DONE`, `LD5=BUSY`, `LD4=OK`, `LD3=mode`, `LD[2:0]=class`) |

---

## Bit-Serial Multiplication Without Multipliers

For activation $x$ with bits $b_k$ ($k = 0$ is the Least Significant Bit, LSB):

$$W \times x = \sum_{k=0}^{B-1} b_k \cdot (W \ll k)$$

For signed two's-complement FC1 inputs, the sign bit $b_{B-1}$ has weight $-2^{B-1}$ and is **subtracted** (`acc - (W << (B-1))`). Every shift is fixed wiring muxing (`0..7` bits left), so **zero multipliers** are ever inferred.

- **Example (`3 × 11`):** `11 = 1011₂` → Plane 0 (`1`): `+3`; Plane 1 (`1`): `+6`; Plane 2 (`0`): skip; Plane 3 (`1`): `+24` → **`3 + 6 + 0 + 24 = 33`**.

---

## Unified Cycle-Count Formula (End-to-End Definition)

Our single canonical definition across RTL, testbenches, firmware, and the dashboard counts **from the first accepted AXI4-Stream beat to `done_pulse`**:

$$\text{Cycles} = 562_{\text{RX}} + 80_{\text{post}} + \left(\left\lceil\frac{64}{16}\right\rceil \cdot 561 + \left\lceil\frac{6}{16}\right\rceil \cdot 64\right) \cdot B = 642 + 2{,}308 \cdot B$$

| Mode | Receive (`RX`) | Prefetch / Post | Pure Compute (`2,308 × B`) | **Total End-to-End** | Latency @ `100 MHz` |
|---|---|---|---|---|---|
| **8-bit (`W8A8`, `SW0=1`)** | `562` | `80` | `18,464` | **`19,106` cycles** | **`191.06 us`** |
| **4-bit (`W4A4`, `SW0=0`)** | `562` | `80` | `9,232` | **`9,874` cycles** | **`98.74 us`** |
| **Ratio (`8b / 4b`)** | — | — | **`2.000x`** | **`1.935x`** | `1.935x` |

*(Cached BRAM rerun excluding the 562-cycle RX phase = compute+post only: `18,544` vs `9,312` cycles, compute+post only (`1.991x`). See [`rtl/README.md`](../../rtl/README.md) and [`proofs/02_rule_ps_pl_5_modules.md`](../../proofs/02_rule_ps_pl_5_modules.md) for module-by-module internals.)*
