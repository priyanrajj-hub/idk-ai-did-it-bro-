# Vivado 2026.1 Bring-Up & Simulation Screenshots (ps4_zedboard)

| # | Screenshot | Stage & Description |
|---|---|---|
| 01 | [01_vivado_2026_start.png](01_vivado_2026_start.png) | 11:35 AM - Vivado 2026.1 launch screen |
| 02 | [02_vivado_open_project_dialog.png](02_vivado_open_project_dialog.png) | 11:58 AM - Opening ps4_zedboard.xpr project dialog |
| 03 | [03_vivado_behav_sim_wrapper_bitstream_ok.png](03_vivado_behav_sim_wrapper_bitstream_ok.png) | 12:28 PM - ps4_zedboard.xpr open with write_bitstream Complete & empty wrapper sim |
| 04 | [04_vivado_post_synth_sim_wrapper.png](04_vivado_post_synth_sim_wrapper.png) | 12:35 PM - Post-Synthesis Functional Simulation view |
| 05 | [05_vivado_post_impl_sim_wrapper.png](05_vivado_post_impl_sim_wrapper.png) | 12:37 PM - Post-Implementation Functional Simulation view (write_bitstream Complete) |
| 06 | [06_vivado_wdb_loaded_collapsed.png](06_vivado_wdb_loaded_collapsed.png) | 12:38 PM - ps4_vivado_demo.wdb loaded via open_vivado_wave.tcl |
| 07 | [07_vivado_wcfg_expanded_top.png](07_vivado_wcfg_expanded_top.png) | 12:39 PM - Grouped signals expanded (Clock, AXIS, Bit-Serial FSM) |
| 08 | [08_vivado_wcfg_expanded_bottom.png](08_vivado_wcfg_expanded_bottom.png) | 12:39 PM - ArgMax & telemetry signals expanded (pred_class=4, compute+post only (1.991x) cycle_count=9,312 in Review 1 WDB, leds=10010100; final E2E standard is 9,874/19,106) |
| 09 | [09_vivado_wcfg_markers_top.png](09_vivado_wcfg_markers_top.png) | 12:40 PM - Waveform view with timeline markers (top groups) |
| 10 | [10_vivado_wcfg_markers_bottom.png](10_vivado_wcfg_markers_bottom.png) | 12:40 PM - Waveform view with timeline markers (bottom groups) |
| 11 | [11_vivado_xsim_zoom_fit_top.png](11_vivado_xsim_zoom_fit_top.png) | 12:42 PM - Zoom Fit 0-5.804 ms top (active_mode 1->0 at 3.82 ms, 2x tile density) |
| 12 | [12_vivado_xsim_zoom_fit_bottom.png](12_vivado_xsim_zoom_fit_bottom.png) | 12:42 PM - Zoom Fit 0-5.804 ms bottom (busy, layer_sel, done_pulse, pred_class, leds) |
| 13 | [13_vivado_xsim_zoom_fit_cursor.png](13_vivado_xsim_zoom_fit_cursor.png) | 12:42 PM - Zoom Fit 0-5.804 ms with cursor at 1.3745 ms |
| 14 | [14_vivado_xsim_zoomed_2x_transition.png](14_vivado_xsim_zoomed_2x_transition.png) | 12:44 PM - Zoomed 3.74-3.95 ms 8b->4b mode switch (45us -> 22.5us/tile) & AXIS burst |
| 15 | [15_vivado_block_design_ps4_system.png](15_vivado_block_design_ps4_system.png) | Vivado 2026.1 Block Design (`ps4_system`): `ps7_0`, `axi_dma_0`, `axi_smc`, `axi_gpio_0`, `rst_ps7_0_100M`, `ps4_core_0` |
| 16 | [16_vivado_impl_device_timing_1413ns.png](16_vivado_impl_device_timing_1413ns.png) | Implemented Device Floorplan (`xc7z020clg484-1`) + Timing Summary (`WNS +1.413 ns`, `TNS 0.000 ns`, `WHS +0.030 ns`, `0` failing endpoints) |
| 17 | [17_vivado_synth_dsp0_reports.png](17_vivado_synth_dsp0_reports.png) | Vivado Synth Utilization (`DSPs = 0 / 220, 0.00%`) + Reports pane |
| 18 | [18_vivado_dsp0_and_timing_combined.png](18_vivado_dsp0_and_timing_combined.png) | Combined Vivado proof: `DSPs = 0 / 220 (0.00%)` AND `WNS +1.413 ns / WHS +0.030 ns` in one screenshot |
| 19 | [19_vivado_power_summary_1757w.png](19_vivado_power_summary_1757w.png) | Vivado Power Summary: `1.757 W` total (`1.610 W` dynamic, `0.147 W` static, `PS7 1.539 W`, `BRAM 0.043 W`) |
| 20 | [20_vivado_hw_manager_programmed.png](20_vivado_hw_manager_programmed.png) | Vivado Hardware Manager (`Digilent/210248B77DE3` Open, `xc7z020_1` -> **`Programmed`**) |
