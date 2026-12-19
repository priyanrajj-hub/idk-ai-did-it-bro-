# Proof 04 — 100 MHz Timing Closure, Zero Latches & Post-Impl Timing Sim Disclosure

- **100 MHz Timing (`reports/timing_summary.rpt`):** `WNS = +1.413 ns`, `TNS = 0.0 ns`, `WHS = +0.03 ns`, `Fmax = 116.46 MHz`.
- **Latches & Critical Warnings:** Post-synth/impl Latches = `0`; synth critical warnings = `0`, impl critical warnings = `0`, DRC errors = `0`.
- **Post-Implementation Routed SDF Timing Simulation (`reports/sim/post_impl_timing_sim.log`):** `PASS` — `PASS: tb_post_impl_timing (checks=29030 | 0 X-states | 8b pred=4 @ 19106 cyc | 4b pred=4 @ 9874 cyc | SDF 100MHz clean)`.
- **Honest Warning Disclosure:** Total `WARNING:` lines = **`97`**, including **`97` `$hold` warnings** in `act_hid_mem_reg` (`RAMB18E1`) during the standalone OOC SDF testbench run. Checked outputs still recorded `0` X-states, and the full routed SoC timing report meets hold timing (`WHS = +0.03 ns`).

## Vivado 2026.1 GUI Proof (Floorplan, Timing & Power)
![Implemented Device Floorplan and Timing Summary](../docs/screenshots/16_vivado_impl_device_timing_1413ns.png)
![Vivado Power Summary 1.757 W](../docs/screenshots/19_vivado_power_summary_1757w.png)
