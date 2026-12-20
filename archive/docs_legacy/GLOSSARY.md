# Project Glossary & Full Forms (`docs/GLOSSARY.md`)

Every technical acronym and domain term used across RTL, firmware, reports, slides, and the Judge RAG, written in simple English with full form on first mention.

See also the machine-readable web glossary at [`judge_rag/public/data/glossary.json`](../judge_rag/public/data/glossary.json) and quick starter table in [`01_GLOSSARY_FULL_FORMS.md`](01_GLOSSARY_FULL_FORMS.md).

| Term | Full Form | Simple Meaning |
|---|---|---|
| **ARM** | Advanced RISC Machine | The dual-core `666.67 MHz` Cortex-A9 processor inside the Zynq PS that loads DMA data, prints UART logs, and runs the C baseline. |
| **ArgMax** | Argument of the Maximum | Picks the winning class index (`0..5`) with the highest final score (lowest index breaks exact ties). |
| **AXI4-Lite** | Advanced eXtensible Interface 4 Lite (`s_axi`) | Low-pin-count register bus (`0x4000_0000`) used by the ARM CPU to configure overrides and read cycle counts / predictions. |
| **AXI4-Stream** | Advanced eXtensible Interface 4 Streaming (`s_axis` / `AXIS`) | High-speed 32-bit one-way data pipe (`TVALID`, `TREADY`, `TLAST`) carrying quantized feature vectors from AXI-DMA into PL Module 1. |
| **BOOT.BIN** | Zynq Bootable SD Image | Combined binary containing the **FSBL** (First Stage Boot Loader), `.bit` PL bitstream, and `.elf` ARM program for standalone microSD boot. |
| **BRAM** | Block Random Access Memory (`RAMB36E1` / `RAMB18E1`) | Dedicated on-chip SRAM memory blocks storing quantized weights (`w8_mem`, `w4_mem`) and input activations (`act_in_mem`). |
| **DMA** | Direct Memory Access (`axi_dma_0`) | Hardware engine that streams input feature bytes from DDR3 SDRAM into the PL over `S_AXI_HP0` without CPU byte-copying loops. |
| **DRC** | Design Rule Check | Automated Vivado electrical/physical sanity checker (must report `0` errors before bitstream generation). |
| **DSP48E1** | Digital Signal Processing 48-bit Slice (7-Series E1) | Built-in hardwired `25x18` multiplier-accumulator block on Zynq-7000 — strictly **forbidden** (`0 / 220` required by Rule 1). |
| **ELF** | Executable and Linkable Format (`.elf`) | Compiled bare-metal C binary (`ps4_demo_app.elf`) executed by ARM Cortex-A9 Core 0. |
| **FC1 / FC2** | Fully Connected Layer 1 / Layer 2 | Dense neural network layers: `561 -> 64` (**FC1**) followed by `64 -> 6` (**FC2**). |
| **FF** | Flip-Flop | 1-bit clocked storage register synchronized to the `100 MHz` PL clock (`FCLK_CLK0`). |
| **Fmax** | Maximum Clock Frequency | Highest safe clock rate computed from `1000 / (10.0 - WNS)` MHz (`116.46 MHz` here against the `100 MHz` constraint). |
| **FPGA** | Field-Programmable Gate Array | Reconfigurable digital logic fabric where all 5 custom Verilog modules operate in parallel. |
| **FSM** | Finite State Machine | Deterministic control unit (`precision_ctrl_fsm.v`) stepping through `RX -> PREFETCH -> COMPUTE -> POST -> DONE`. |
| **HIL** | Hardware-in-the-Loop (`tools/hil_test.py`) | Automated verification running live test vectors on the physical ZedBoard over `115200 8N1` UART against Python golden vectors. |
| **IMU** | Inertial Measurement Unit | Motion sensor combining a 3-axis accelerometer and 3-axis gyroscope. |
| **JTAG** | Joint Test Action Group (`J17 PROG`) | USB programming/debug interface used by Vivado Hardware Manager and `xsdb` (`sw/deploy_zedboard.py`). |
| **LD[7:0]** | User LEDs `LD0..LD7` | Eight surface-mount board LEDs displaying predicted class, active mode, match flag, busy, done toggle, and `0-DSP48` indicator (`LD7`). |
| **LSB / MSB** | Least Significant Bit / Most Significant Bit | Bit `0` (`weight * 2^0`) fed first vs. bit `B-1` (sign bit subtracted in signed two's-complement FC1 inputs). |
| **LUT** | Look-Up Table | Configurable `6-input` FPGA logic block building our shift muxes and carry-chain add/subtract units (`(* use_dsp = "no" *)`). |
| **MAC** | Multiply-ACcumulate | Standard `a * w + acc` hardware operation replaced here by shift-and-add bit-serial decomposition. |
| **MLP** | Multi-Layer Perceptron | Feed-forward classifier (`561 -> 64 -> 6` with **ReLU** activation). |
| **OOC** | Out-of-Context Synthesis | Isolated Vivado synthesis/power build (`compare_mac_vivado.tcl`) benchmarking our 16-PE core directly against parallel MAC cores. |
| **PE** | Processing Element | Parallel shift-and-add/subtract neuron compute lane (`P = 16` PEs in `bit_serial_pe_array.v`, `26-bit` accumulators). |
| **PL / PS** | Programmable Logic / Processing System | The custom FPGA fabric vs. the dual-core ARM Cortex-A9 CPU inside the Zynq-7000 **SoC** (System on Chip). |
| **QAT / STE** | Quantization-Aware Training / Straight-Through Estimator | PyTorch training technique simulating integer bit-widths and power-of-two shifts during training so `W8A8` (`94.88%`) and `W4A4` (`95.22%`) keep high accuracy. |
| **ReLU** | Rectified Linear Unit | Non-linearity clamping negative hidden activations to `0` (`max(0, x)`), making FC2 inputs strictly unsigned. |
| **RTL** | Register-Transfer Level | Synthesizable Verilog hardware description (`rtl/*.v`) verified prior to bitstream build. |
| **SDF** | Standard Delay Format | Routed gate-level wire & cell timing file used in `post_impl_timing_sim.tcl` to verify `0` top-level X-states at `100 MHz`. |
| **SW[7:0]** | ZedBoard Slide Switches `SW0..SW7` | `SW0` dynamically chooses 8-bit vs. 4-bit mode; `SW[7:1]` selects test sample index `0..299` on board. |
| **TNS / WNS / WHS** | Total Negative Slack / Worst Negative Slack / Worst Hold Slack | Static timing analysis margins (`WNS >= 0`, `TNS = 0`, `WHS >= 0` required at `100 MHz`). |
| **UART** | Universal Asynchronous Receiver-Transmitter (`J14`) | USB-serial interface running at `115200 8N1` carrying human-readable summaries + `@JSON` packets. |
| **UCI HAR** | UCI Human Activity Recognition Dataset | Standard `561-feature`, `6-class` benchmark (`7,352` train / `2,947` test samples). |
| **Verilog / SystemVerilog** | IEEE 1364 / 1800 Hardware Description Languages | Textual circuit description languages used in `rtl/` and `tb/`. |
| **W8A8 / W4A4** | 8-bit Weights & Activations / 4-bit Weights & Activations | Two quantized bit-widths supported dynamically on hardware with no bitstream reload. |
| **XDC / XSA** | Xilinx Design Constraints / Xilinx Support Archive | Digilent ZedBoard pinout file (`zedboard_ps4.xdc`) and Vivado hardware handoff archive (`ps4_system_wrapper.xsa`). |
