# Proof 02 — True PS–PL Co-Design & Five Mandatory PL Modules

- **PL (100 MHz, Verilog, `rtl/ps4_bitserial_top.v`):**
  1. `rtl/bit_serial_serializer_bram.v` — AXI4-Stream slave (32b -> 8b unpacker, `TVALID`/`TREADY`/`TLAST`), `(* ram_style = "block" *)` weight & activation BRAMs, LSB-first plane mux.
  2. `rtl/bit_serial_pe_array.v` — `P = 16` PEs, `26b` signed accumulators, add/sub shifted weights, sign-plane subtract.
  3. `rtl/precision_ctrl_fsm.v` — `SW0` 2-FF sync & start-of-inference mode latch, FC1->FC2 sequencer, unified `first AXIS beat -> done_pulse` cycle counter.
  4. `rtl/post_proc_argmax.v` — 26b bias add, ReLU (FC1), arithmetic right shift, saturate (`8b`/`4b`), strict-`>` hardware ArgMax.
  5. `rtl/axi_demo_if.v` — 9 AXI4-Lite registers (`0x00..0x20`), `dsp48_zero_flag`, `CYC_4B_LAST`/`CYC_8B_LAST`, ZedBoard `LD[7:0]`.
- **ARM PS (`sw/main.c`):** Only handles AXI-DMA MM2S frame loading (`model_data.h`/UART), AXI4-Lite orchestration, unaccelerated `-O2` C baseline (Cortex-A9 Global Timer), and UART JSON UI.
- **Honest Compliance Status (`PARTIAL`):** On `main`, AXI-DMA streams input feature vectors (`564 B`) while weights are loaded at bitstream generation via BRAM `.mem` initialization; DMA weight loading is drafted on branch `v2-upgrade` (not merged).
