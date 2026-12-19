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
| 08 | [08_vivado_wcfg_expanded_bottom.png](08_vivado_wcfg_expanded_bottom.png) | 12:39 PM - ArgMax & telemetry signals expanded (pred_class=4, compute+post-only cycle_count=9,312 in Review 1 WDB, leds=10010100; final E2E standard is 9,874/19,106) |
| 09 | [09_vivado_wcfg_markers_top.png](09_vivado_wcfg_markers_top.png) | 12:40 PM - Waveform view with timeline markers (top groups) |
| 10 | [10_vivado_wcfg_markers_bottom.png](10_vivado_wcfg_markers_bottom.png) | 12:40 PM - Waveform view with timeline markers (bottom groups) |
| 11 | [11_vivado_xsim_zoom_fit_top.png](11_vivado_xsim_zoom_fit_top.png) | 12:42 PM - Zoom Fit 0-5.804 ms top (active_mode 1->0 at 3.82 ms, 2x tile density) |
| 12 | [12_vivado_xsim_zoom_fit_bottom.png](12_vivado_xsim_zoom_fit_bottom.png) | 12:42 PM - Zoom Fit 0-5.804 ms bottom (busy, layer_sel, done_pulse, pred_class, leds) |
| 13 | [13_vivado_xsim_zoom_fit_cursor.png](13_vivado_xsim_zoom_fit_cursor.png) | 12:42 PM - Zoom Fit 0-5.804 ms with cursor at 1.3745 ms |
| 14 | [14_vivado_xsim_zoomed_2x_transition.png](14_vivado_xsim_zoomed_2x_transition.png) | 12:44 PM - Zoomed 3.74-3.95 ms 8b->4b mode switch (45us -> 22.5us/tile) & AXIS burst |
