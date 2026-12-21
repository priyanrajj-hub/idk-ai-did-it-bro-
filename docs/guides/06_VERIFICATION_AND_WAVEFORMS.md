# 06 · Self-Checking Verification, Testbenches & Waveforms

Every core PL module has a dedicated self-checking Verilog testbench verifying bit-exact equivalence against the Python golden reference (`golden/vectors/`), plus full-system simulation across **all `2,947` UCI HAR test vectors in both modes (`5,894` inferences, `0` mismatches)** and routed post-implementation **SDF** (Standard Delay Format) timing simulation (`0` top-level X-states).

---

## 1. Self-Checking Testbench Summary ([`reports/sim_results.json`](../../reports/sim_results.json))

| Suite | Tool | What It Checks | Result | Log File |
|---|---|---|---|---|
| `tb_mod1_serializer_bram` | Icarus 12.0 | `TVALID` gaps, `TREADY` backpressure, `561` bytes unpacked, 8b/4b weights & LSB-first planes | [x] **PASS** | [`reports/sim/mod1_serializer_bram.log`](../../reports/sim/mod1_serializer_bram.log) |
| `tb_mod2_pe_array` | Icarus 12.0 | `16` PEs, signed FC1 / unsigned FC2, 8b/4b, `±9.19M` worst-case accumulators | [x] **PASS** | [`reports/sim/mod2_pe_array.log`](../../reports/sim/mod2_pe_array.log) |
| `tb_mod3_precision_ctrl` | Icarus 12.0 | `SW0` 2-FF sync, AXI override, MSB-only `sign_plane` on FC1, **`19,106` / `9,874` cyc** (`1.935x`) | [x] **PASS** | [`reports/sim/mod3_precision_ctrl.log`](../../reports/sim/mod3_precision_ctrl.log) |
| `tb_mod4_post_proc_argmax` | Icarus 12.0 | 26b bias, ReLU, `>>>` shifts, saturation, 20 golden FC2 vectors, lowest-index tie-break | [x] **PASS** | [`reports/sim/mod4_post_proc_argmax.log`](../../reports/sim/mod4_post_proc_argmax.log) |
| `tb_mod5_axi_demo_if` | Icarus 12.0 | Skewed AW/W handshakes, `0-DSP48` flag, 4b/8b cycle registers, counters, `LD[7:0]` | [x] **PASS** | [`reports/sim/mod5_axi_demo_if.log`](../../reports/sim/mod5_axi_demo_if.log) |
| `sys_vcd_1` / `sys_iverilog_20` | Icarus 12.0 | Full top-level system (`20` samples × 2 modes + stalls, mid-flight `SW0` flip, VCD dump) | [x] **PASS** | [`reports/sim/sys_iverilog_20.log`](../../reports/sim/sys_iverilog_20.log) |
| **`verilator_2947_full`** | Verilator 5.055 | **ALL `2,947 × 2 = 5,894` inferences**: 8b `2,796/2,947` (`94.88%`) @ `19,106` cyc, 4b `2,806/2,947` (`95.22%`) @ `9,874` cyc, **`0` mismatches** | [x] **PASS** | [`reports/sim/verilator_2947_full.log`](../../reports/sim/verilator_2947_full.log) |
| `xsim_20` | Vivado `xsim` 2026.1 | Full system `20` samples × 2 modes matching `19,106` / `9,874` cyc | [x] **PASS** | [`reports/sim/xsim_20.log`](../../reports/sim/xsim_20.log) |
| **`post_impl_timing_sim`** | Vivado `xsim` + SDF | Routed netlist @ `100 MHz`: **`29,030` X-state checks, `0` X-states**, `8b pred=4 @ 19,106`, `4b pred=4 @ 9,874` *(caveat: `97 $hold` OOC SDF warnings on `RAMB18E1.v` inside `act_hid_mem_reg`; full-SoC STA `WHS = +0.030 ns`)* | [x] **PASS** *(see caveat)* | [`reports/sim/post_impl_timing_sim.log`](../../reports/sim/post_impl_timing_sim.log) |
| Automated Python & Web Suite | `pytest` + Playwright | `golden` (`6`), `hil_mock` (`3`), `app` (`2`), `number_consistency` (`2`), `rag_eval` (`1`), Chromium Playwright + `/api/infer` `2,947 × 2` (`0` mismatches) | [x] **PASS** | [`tests/`](../../tests/), [`judge_rag/test_vercel_local.mjs`](../../judge_rag/test_vercel_local.mjs) |

---

## 2. Simulation Waveforms

### Vivado `xsim` Behavioural Overview (`ps4_vivado_demo.wcfg`)
![Vivado xsim Overview Waveform](../waveforms/vivado_xsim_overview.png)

### Vivado `xsim` Zoomed Transition (`TVALID`/`TREADY` + `tile_idx` + `plane_idx`)
![Vivado xsim Zoomed Transition](../waveforms/vivado_xsim_zoom_transition.png)

### 8-bit (`19,106` cyc) vs. 4-bit (`9,874` cyc) End-to-End Comparison
![8-bit vs 4-bit Waveform Plot](../waveforms/waveform_4b_vs_8b.png)

### Bit-Plane Zoom Detail (`x_bit_out`, `plane_idx`, `sign_plane`)
![Bit-Plane Zoom Detail](../waveforms/waveform_zoom_detail.png)

Interactive waveform files: [`docs/waveforms/ps4_system_demo.vcd`](../waveforms/ps4_system_demo.vcd), [`docs/waveforms/ps4_vivado_demo.wdb`](../waveforms/ps4_vivado_demo.wdb), [`docs/waveforms/ps4_vivado_demo.wcfg`](../waveforms/ps4_vivado_demo.wcfg). All 14 Vivado GUI captures: [`docs/screenshots/`](../screenshots/).
