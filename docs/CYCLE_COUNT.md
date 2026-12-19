# Inference Clock-Cycle Reconciliation & Post-Implementation Simulation Diagnosis

> **What is this file?** Exact mathematical reconciliation of every cycle count seen across the golden cycle model (`golden/07_cycle_model.py`), RTL (`rtl/precision_ctrl_fsm.v`), Vivado `xsim` waveforms, live ZedBoard `COM14`, and website, plus the root-cause explanation for the earlier Vivado post-implementation waveform screenshot showing `ZZZZ` / `X`.

---

## 1. Exact Cycle-Count Definition & Formula

### A. Canonical Active-Compute Definition (`18,544` vs `9,312`) — Matches All Repo RTL, Sims & Website
In `rtl/precision_ctrl_fsm.v` (lines 116–120), `cycle_count` resets to `0` at `rx_done` / `rerun_pulse` and increments on every clock cycle spent in the compute and post-processing states (`ST_PREFETCH`, `ST_COMPUTE`, `ST_POST`, `ST_POST_DRAIN`) until `ST_DONE`:

| Stage | Tiles (`ceil(N_out/16)`) | Inputs (`N_in`) | Compute (`Tiles * N_in * B`) | FSM Overhead (`1 Prefetch + N_out_tile Post + 1 Drain`) | 8-Bit (`B = 8`) Total | 4-Bit (`B = 4`) Total |
|---|---:|---:|---:|---:|---:|---:|
| **Layer 1 (`FC1`: `561 -> 64`)** | `4` | `561` | `2,244 * B` | `4 * (1 + 16 + 1) = 72` | `18,024` | `9,048` |
| **Layer 2 (`FC2`: `64 -> 6`)** | `1` | `64` | `64 * B` | `1 * (1 + 6 + 1) = 8` | `520` | `264` |
| **Core Compute Formula Only** (`ceil(N_out/16)*N_in*B`) | — | — | **`2,308 * B`** | `0` | `18,464` | `9,232` |
| **Complete PL Active Execution (`2,308 * B + 80`)** | `5` | `625` | `2,308 * B` | `80` | **`18,544`** (`185.44 us`) | **`9,312`** (`93.12 us`) |

- **Speedup Ratio (`8-bit / 4-bit`):** `18,544 / 9,312 = 1.9914x` (`1.991x` displayed at 3 decimal places).
- Every testbench (`tb_mod3_precision_ctrl.v`, `tb_ps4_system.v`, Verilator `2,947 x 2`, Vivado `xsim_20`) and `/api/infer` (`judge_rag/lib/ps4_engine.mjs`) reports **exactly `18,544` (8-bit) and `9,312` (4-bit)** under this canonical definition.

---

## 2. Why Two Other Numbers Appeared Earlier (Reconciled to the Exact Cycle)

| Observed Value | Where Observed | Exact Explanation |
|---|---|---|
| **`18,291` (`< 18,544`)** | Mid-run Vivado `xsim` waveform cursor screenshot | Sampled **mid-inference** near FC2 input ~32 (`18,544 - 18,291 = 253` cycles remaining before `ST_DONE`), NOT at `done_pulse`. Once `done_pulse` fires (`ST_DONE`), `cycle_count == 18,544`. |
| **`19,106` (8b) / `9,874` (4b)** | Live ZedBoard probe on `COM14` (running earlier flashed bitstream) | Earlier PL bitstream counted **AXIS-RX-inclusive** cycles starting on the first accepted `AXI4-Stream` beat instead of `rx_done`: `141` 32-bit beats unpacked at 1 byte/clock take `561` write cycles + `1` `rx_done` transition = **`562` RX cycles** (`18,544 + 562 = 19,106`; `9,312 + 562 = 9,874`). Updating `sw/build/BOOT.BIN` brings the flashed counter directly to `18,544` / `9,312`. |

---

## 3. Root-Cause Diagnosis: Earlier Post-Implementation Wrapper Simulation (`ZZZZ` / `X`)

In `docs/screenshots/05_vivado_post_impl_sim_wrapper.png`, Vivado's GUI *"Run Post-Implementation Functional Simulation"* simulated the block-design top-level wrapper (`ps4_system_wrapper`) without a testbench wrapper:

1. **No Stimulus on Zynq Top Ports:** `ps4_system_wrapper` only exposes external pins (`DDR`, `FIXED_IO`, `sw0`, `btns`, `leds`). Because the internal Zynq `PS7` simulation stub does not drive `FCLK_CLK0` (`100 MHz`), assert `rst_n` (`0 -> 1`), or issue `AXI-DMA` memory bursts automatically, internal registers stay `X` and unconnected wrapper nodes show `Z`.
2. **Resolved by Self-Checking `tb_ps4_system` in Vivado `xsim`:** Simulating `ps4_bitserial_top` directly through `tb/tb_ps4_system.v` (`python3 tb/run_sims.py --tool xsim`) drives synchronous `100 MHz clk`, synchronous active-low `rst_n`, initializes the 5 BRAM `.mem` files via `$readmemh`, and streams 141-beat AXI4-Stream frames — achieving **20/20 (`100.00%`)** bit-exact **PASS** at **`18,544` / `9,312`** cycles (captured in `docs/screenshots/13_vivado_xsim_zoom_fit_cursor.png` and `14_vivado_xsim_zoomed_2x_transition.png`).
