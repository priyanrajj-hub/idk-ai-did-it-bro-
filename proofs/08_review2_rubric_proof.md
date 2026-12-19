# Proof 08 — Review 2 Technical Audit Rubric (25 Marks)

- **Simulation & Testbench (8/8):** 5/5 module unit TBs + 20-sample Icarus & xsim + full 2,947x2 Verilator (`0` mismatches) + post-impl SDF timing sim (`0` X-states).
- **RTL Quality (6/6):** Synchronous `rst_n`, `0` latches, Block RAM inference, `0` DSP48E1.
- **Synthesis & Resources (5/5):** Fits `XC7Z020` cleanly (`5.41%` LUTs, `WNS +1.413 ns`).
- **PS–PL Integration (6/6):** Packaged IP `ps4_core_0` integrated with `ps7_0`, `axi_dma_0`, `axi_gpio_0` (`Zedboard-Master.xdc`).
