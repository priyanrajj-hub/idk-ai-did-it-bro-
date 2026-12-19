# Waveform Viewing & Clean Screenshot Workflow (Vivado 2026.1 & GTKWave)

Why did Vivado initially show flat `ZZZZ` lines? Because clicking **Run Simulation** directly on `ps4_system_wrapper` runs the top-level hardware wrapper *without* any clock, reset, AXI-DMA beats, or testbench stimulus.

Use either workflow below to view and screenshot the real, bit-exact PL simulation signals.

---

## Method 1 — Inside Your Already-Open Vivado 2026.1 Window (Recommended for Judges)

We pre-simulated `tb_ps4_system` (`+N_SAMPLES=1`: one full 8-bit inference + one full 4-bit inference) and logged every internal PL module signal to `docs/waveforms/ps4_vivado_demo.wdb`.

1. In the **Tcl Console** at the bottom of your open Vivado window, paste this **one line** and press **Enter**:
   ```tcl
   source "<REPO_ROOT>/docs/waveforms/open_vivado_wave.tcl"
   ```
2. Vivado opens a **color-coded, grouped** waveform window (`PS4_BitSerial_Waveforms`) containing 4 groups:
   - `1_Clock_and_SW0`: `clk`, `rst_n`, `sw0`, `active_mode`
   - `2_AXI_Stream_Serializer`: `s_axis_tvalid`, `s_axis_tready`, `s_axis_tlast`, `s_axis_tdata`, `rx_byte_cnt`, `rx_done`
   - `3_BitSerial_FSM_and_PE`: `busy`, `layer_sel`, `tile_idx`, `pe_en`, `plane_idx`, `sign_plane`, `x_bit_out`, `w_vec_out`
   - `4_PostProc_ArgMax_Telemetry`: `done_pulse`, `pred_class`, `cycle_count`, `leds[7:0]`
3. **Three Crisp Screenshots to Capture (`Win + Shift + S` or Vivado *File -> Export -> Export Waveform Image*):**
   - **Shot A — Side-by-Side 8-bit vs. 4-bit Switch:** Zoom across **`3,620,000 ns` (`3.62 ms`) to `3,960,000 ns` (`3.96 ms`)**. You see `sw0` switching from `1 -> 0` right between the final 8-bit sample and the first 4-bit sample (~2x narrower!), plus `leds[7] = 1` (`0-DSP48` indicator). **Cycle-count clarification (see [CYCLE_COUNT.md](CYCLE_COUNT.md)):** current RTL measures end-to-end latency from first accepted AXIS beat to `done_pulse`: **`19,106` cycles (`191.06 us`)** in 8-bit mode vs. **`9,874` cycles (`98.74 us`)** in 4-bit mode (**`1.935x`**). The earlier `18,544` / `9,312` (`185.44 us` / `93.12 us`, **`1.991x`**) numbers correspond to **compute+post only** (cached BRAM `rerun_pulse`, skipping the 562-cycle AXI-Stream RX load). Or click **Zoom Fit** (`[ ]`) to view all 20 x 8-bit + 20 x 4-bit inferences (`0..5.80 ms`).
   - **Shot B — AXI-Stream Stall & LSB-First Plane Loop Zoom:** Zoom across **`5,350 ns` to `6,300 ns`** (`~5.35 us..6.30 us`). Shows `s_axis_tvalid` & `s_axis_tready` backpressure beats, `rx_done` pulse, `plane_idx` counting `0 -> 7` (LSB to MSB), and `sign_plane` pulsing cleanly on `b = 7`!
   - **Shot C — Layer Transition & ArgMax Completion:** Zoom around **`188,000 ns` to `199,000 ns`**. Shows `layer_sel` flipping `0 -> 1` (FC1 -> FC2), `done_pulse = 1`, `pred_class = 4` (Standing), and final `cycle_count = 19,106` end-to-end (`18,544` compute+post only; note that an earlier screenshot cursor placed mid-FC2 before `done_pulse` read `18,291`).

> **Pro tip for clean white-background PPT screenshots in Vivado:** Right-click the black waveform canvas -> **Wave Options** (or click the gear icon on the waveform toolbar) to switch to crisp readable radices (`Unsigned` for `cycle_count`, `pred_class`, `plane_idx`; `Binary` for `leds`), or use Method 2 / our pre-rendered publication PNGs!

---

## Method 2 — Instant GTKWave View (`ps4_system_demo.vcd` + Saved Layout)

Run from PowerShell (takes 2 seconds, zero Vivado delay):
```bash
gtkwave "docs/waveforms/ps4_system_demo.vcd" "docs/waveforms/ps4_demo.gtkw"
```
1. All 4 signal groups open automatically in color-coded order.
2. Press **`Alt + F`** (**Zoom Fit**) for Shot A (`8b` vs `4b`), or use the top `From:`/`To:` boxes (`5.35us` to `6.30us`) for Shot B.
3. For a clean white background suitable for slides: **File -> Print To File -> PNG/PDF** (or edit Preferences -> white canvas).

---

## Pre-Rendered Slide-Ready Waveform PNGs Already Generated
- [docs/waveforms/waveform_4b_vs_8b.png](waveforms/waveform_4b_vs_8b.png)
- [docs/waveforms/waveform_zoom_detail.png](waveforms/waveform_zoom_detail.png)
