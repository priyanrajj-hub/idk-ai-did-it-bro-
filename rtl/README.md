**What is this file?** This guide explains all 7 Verilog files in `rtl/` and lists the honest code-audit caveats kept intentionally unchanged to match the verified Vivado 2026.1 reports.

# RTL Hardware Modules (`rtl/`)

The PL (Programmable Logic) accelerator runs at `100 MHz` on the Digilent ZedBoard (`xc7z020clg484-1`). It performs `561 -> 64 -> 6` MLP (Multi-Layer Perceptron) inference with zero DSP48E1 (Digital Signal Processing slice) multipliers.

> **Important:** The files in `rtl/*.v` are intentionally kept untouched in this maintenance pass. Editing them without re-running Vivado 2026.1 would make the verified netlist, bitstream metadata, and `.rpt` (report) files stale.

## File Guide (All 7 Files)

| File | Role | Plain-Language Summary |
|---|---|---|
| `rtl/bit_serial_serializer_bram.v` | Module 1 (Input + Memory) | Receives 32-bit AXI4-Stream (Advanced eXtensible Interface 4 Stream) beats from DMA (Direct Memory Access). Unpacks `4` bytes per beat into input BRAM (Block Random-Access Memory). Holds tiled 8-bit and 4-bit weights plus hidden activations. Feeds 16 weights and 1 activation bit (`x_bit_out`) per clock cycle, LSB (Least Significant Bit) first. |
| `rtl/bit_serial_pe_array.v` | Module 2 (Compute Core) | Holds `16` PEs (Processing Elements) with 26-bit signed accumulators. Shifts each weight left by `plane_idx` (`0..7`) using pure wiring. Adds when `x_bit == 1`, or subtracts on the signed FC1 (Fully Connected layer 1) MSB (Most Significant Bit) plane. Uses zero `*` multipliers and carries `(* use_dsp = "no" *)`. |
| `rtl/precision_ctrl_fsm.v` | Module 3 (Control FSM) | FSM (Finite-State Machine) that sequences `IDLE -> PREFETCH -> COMPUTE -> POST -> POST_DRAIN -> DONE`. Synchronizes slide switch `SW0` (`0` = 4-bit, `1` = 8-bit) with a 2-FF (flip-flop) synchronizer and supports software override. Latches precision mode once at inference start. Counts cycles from first accepted stream beat to `done_pulse` (`19,106` in 8-bit, `9,874` in 4-bit, zero stalls). |
| `rtl/post_proc_argmax.v` | Module 4 (Post-Processing) | Two-stage pipeline. Stage 1 picks 1 of 16 accumulators and adds the 26-bit signed bias from ROM (Read-Only Memory). Stage 2 runs ReLU (Rectified Linear Unit) for FC1 only, arithmetic right shift, saturation, and deterministic ArgMax (argument of maximum; lowest class index wins ties). Carries `(* use_dsp = "no" *)`. |
| `rtl/axi_demo_if.v` | Module 5 (Register + LEDs) | AXI4-Lite slave register block (`0x00..0x20`) for control, status, prediction, cycle counters, and config metadata. Drives ZedBoard `LD[7:0]` LEDs (Light-Emitting Diodes). Supports physical `SW0` polling and software precision override. |
| `rtl/ps4_bitserial_top.v` | Top-Level Wrapper | Connects Modules 1–5 under one `100 MHz` clock (`clk` / `rst_n`). Exposes AXI4-Stream slave, AXI4-Lite slave, `sw0`, and `leds[7:0]`. Carries `(* use_dsp = "no" *)` at the module root. |
| `rtl/mac_baseline_ref.v` | Comparison Only (NOT in Bitstream) | Reference 16-PE conventional parallel MAC (Multiply-Accumulate) array using `*` multipliers. Supports `FORCE_LUT=1` (LUT, Look-Up Table, multipliers) or `FORCE_LUT=0` (DSP48E1 slices). Used strictly for OOC (Out-of-Context) area and power comparison against `bit_serial_pe_array.v`. |

## Register Map (`axi_demo_if.v`)

- `0x00` `CTRL` (RW, Read/Write): `[0]` rerun pulse, `[1]` override enable, `[2]` override mode (`1`=8b, `0`=4b), `[3]` clear stats, `[6:4]` expected label, `[7]` expected valid.
- `0x04` `STATUS` (RO, Read-Only): `[0]` busy, `[1]` done sticky, `[2]` active mode, `[3]` live `SW0`, `[4]` zero-DSP flag, `[7:5]` predicted class, `[8]` match flag, `[31:16]` magic `0x5053`.
- `0x08` `PREDICTION` (RO): `[2:0]` predicted class, `[6:4]` expected label, `[7]` match flag, `[15:8]` max logit, `[16]` active mode.
- `0x0C` `CYCLE_COUNT` (RO): latest inference cycles.
- `0x10` `TOTAL_COUNT` (RO): total completed inferences.
- `0x14` `CORRECT_COUNT` (RO): correct inferences when `expected_valid=1`.
- `0x18` `CYCLE_4B_LAST` (RO): most recent 4-bit inference cycle count.
- `0x1C` `CYCLE_8B_LAST` (RO): most recent 8-bit inference cycle count.
- `0x20` `CONFIG_META` (RO): shift config bits `[29:10]` plus live `rx_byte_cnt` in `[9:0]`.

## Honest Audited Caveats (Intentionally Unchanged)

These items were flagged during code audit and documented here instead of editing RTL, so the verified Vivado 2026.1 reports remain valid:

1. **`CONFIG_META[9:0]` returns live `rx_byte_cnt`, not `10'd16`.** The header comment on line 14 of `axi_demo_if.v` says `10'd16`, but line 203 drives `rx_byte_cnt` (byte count from the last AXI4-Stream load, `561` after a full vector). Firmware and UI should read `PE_COUNT=16` from metadata (`metrics.json`), not `CONFIG_META[9:0]`.
2. **Redundant `s_axis_tlast` check in `bit_serial_serializer_bram.v` (line 113).** The expression `rem_after_first == 10'd0 || s_axis_tlast && (rem_after_first == 10'd0)` simplifies to `rem_after_first == 10'd0`. Also, asserting `s_axis_tlast` early with `>= 4` bytes remaining does not abort the frame early.
3. **Back-to-back write edge case on `s_axi_awready` / `s_axi_wready` (`axi_demo_if.v`, lines 122–133).** Both ready signals are registered without masking `!(ready && valid)` (unlike `s_axi_arready` on line 186). On the cycle immediately after a handshake, ready can stay high for one extra clock. Single-beat Zynq PS (`Xil_Out32`) writes work cleanly, because the master waits for `BVALID` before issuing the next write.
4. **`rerun_pulse` gating (`precision_ctrl_fsm.v`, line 139).** `rerun_pulse` is only checked in `ST_IDLE`. Any pulse issued while the engine is busy or receiving a stream is ignored. When accepted, it skips stream RX and resets `cycle_count` to `0`, reporting rerun-only compute+post cycles (`18,544` / `9,312`) instead of full stream-to-done cycles (`19,106` / `9,874`).
5. **`STATUS[4]` and `leds[7]` are tied to `1'b1` (`axi_demo_if.v`, lines 194 and 213).** These are constant design flags meaning "0 DSP48E1 slices by construction." Actual zero-DSP48E1 proof comes from Vivado and Yosys synthesis/implementation reports, not from runtime hardware sensing.
6. **Missing `(* use_dsp = "no" *)` on 3 submodules.** `bit_serial_serializer_bram.v`, `precision_ctrl_fsm.v`, and `axi_demo_if.v` omit the local attribute. `ps4_bitserial_top.v`, `bit_serial_pe_array.v`, and `post_proc_argmax.v` already apply it, and the full Vivado implementation reports `0/220` DSP48E1 slices used.
