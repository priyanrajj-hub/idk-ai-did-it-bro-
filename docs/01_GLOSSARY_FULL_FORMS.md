# Glossary & Full Forms — PS 4

> **What is this file?** A plain-English dictionary giving the full form and one-line meaning of every acronym and technical term used in this project.

| Term | Full Form | Simple One-Line Meaning |
|---|---|---|
| **MAC** | Multiply-Accumulate | A math operation (`a * b + c`) that multiplies two numbers and adds the result into a running sum; our accelerator avoids hardware multipliers completely. |
| **FPGA** | Field-Programmable Gate Array | A chip made of reconfigurable logic blocks and wires that we program to act as custom digital hardware. |
| **PS** | Processing System | The dual-core ARM processor, memory controller, and standard peripherals inside the Xilinx Zynq-7000 chip. |
| **PL** | Programmable Logic | The FPGA fabric side of the Zynq-7000 chip where our 5 custom Verilog hardware modules run at `100 MHz`. |
| **ARM** | Advanced RISC Machine (ARM Cortex-A9) | The general-purpose CPU (`Central Processing Unit`) inside the Zynq PS that boots firmware, manages DMA, and runs the unaccelerated C baseline. |
| **SoC** | System on Chip | A single chip (`xc7z020clg484-1`) that combines the ARM PS and FPGA PL together. |
| **DSP48E1** | Digital Signal Processing 48-Bit Slice (7-Series) | Dedicated hard multiplier-accumulator blocks on the FPGA; PS 4 strictly enforces `0 / 220` DSP48E1 slices used. |
| **LUT** | Look-Up Table | A tiny programmable memory cell inside the FPGA used to implement combinational logic, adders, and multiplexers (`53,200` available on ZedBoard). |
| **FF** | Flip-Flop | A 1-bit clocked memory register inside the FPGA that holds state from one clock edge to the next (`106,400` available on ZedBoard). |
| **BRAM** | Block Random-Access Memory | Dedicated fast on-chip SRAM (`Static RAM`) tiles inside the PL (`140` x `36 Kb` tiles available on ZedBoard) used here to store weights, biases, and activations. |
| **RTL** | Register-Transfer Level | A hardware design style describing data flow between registers and combinational logic on every clock cycle. |
| **HDL** | Hardware Description Language | A text language (such as Verilog) used to describe digital circuits rather than sequential CPU programs. |
| **Verilog** | Verilog Hardware Description Language | The standard HDL (`IEEE 1364`) used to write all 5 core modules in `rtl/`. |
| **FSM** | Finite State Machine | A control circuit that steps through named states (`IDLE -> PREFETCH -> COMPUTE -> POST -> DONE`) on clock edges. |
| **PE** | Processing Element | One small compute lane in our hardware array; we run `16` parallel PEs (`P = 16`), each with a 26-bit shift-and-add accumulator. |
| **AXI** | Advanced eXtensible Interface | ARM's standard on-chip bus family connecting the PS and PL blocks cleanly. |
| **AXI4-Stream** | Advanced eXtensible Interface 4 Stream | A high-speed, address-free streaming bus used by AXI-DMA to send `32-bit` feature packets into Module 1. |
| **AXI4-Lite** | Advanced eXtensible Interface 4 Lite | A simple 32-bit register read/write bus used by the ARM PS to configure control flags and read predictions/cycle counts from Module 5 (`0x40000000`). |
| **DMA** | Direct Memory Access | A hardware data mover (`axi_dma_0` at `0x40400000`) that streams feature vectors from DDR3 memory to the PL without CPU copying byte-by-byte. |
| **TVALID** | Transfer Valid (AXI4-Stream) | Handshake signal driven by the sender (`AXI-DMA`) saying valid data is currently on `TDATA`. |
| **TREADY** | Transfer Ready (AXI4-Stream) | Handshake signal driven by the receiver (Module 1) saying it can accept data on this clock edge (drops low for backpressure stalls). |
| **TLAST** | Transfer Last (AXI4-Stream) | Signal pulsed on the final `32-bit` word (beat `141` of `141`) to mark the end of a `561`-byte input frame. |
| **TVALID/TREADY/TLAST** | AXI4-Stream Handshake Trio | The three control wires (`TVALID`, `TREADY`, `TLAST`) that move frames safely without dropping bytes even when stalled. |
| **MLP** | Multi-Layer Perceptron | A feedforward neural network with fully connected layers (`561 -> 64 -> 6` in our design). |
| **ReLU** | Rectified Linear Unit | An activation function (`max(0, x)`) that turns negative neuron sums into `0` and leaves positive values unchanged. |
| **ArgMax** | Argument of the Maximum | Finds the index (`0..5`) of the largest output score (logit) to pick the winning activity class. |
| **QAT** | Quantization-Aware Training | Training a neural network while simulating low-bit integer rounding (`STE` [`Straight-Through Estimator`]) so small 4-bit or 8-bit weights stay accurate. |
| **W8A8** | 8-Bit Weights and 8-Bit Activations | High-accuracy hardware mode (`SW0 = 1`) using 8-bit signed weights/inputs (`B = 8` bit-planes, `18,544` cycles). |
| **W4A4** | 4-Bit Weights and 4-Bit Activations | Fast low-latency hardware mode (`SW0 = 0`) using 4-bit signed weights/inputs (`B = 4` bit-planes, `9,312` cycles). |
| **W8A8/W4A4** | 8-bit & 4-bit Precision Modes | The two runtime precision modes selectable live on ZedBoard slide switch `SW0`. |
| **LSB** | Least Significant Bit | The rightmost bit (`bit 0`, worth `2^0 = 1`) of a binary number; our serializer emits bits LSB-first. |
| **MSB** | Most Significant Bit | The leftmost bit (`bit B-1`, worth `-2^(B-1)` in two's complement) carrying the negative sign weight. |
| **LSB/MSB** | Least / Most Significant Bit | The lowest-weight bit (`b = 0`) and highest-weight sign bit (`b = B - 1`) of a binary activation word. |
| **UCI HAR** | University of California Irvine Human Activity Recognition | Standard benchmark dataset (`7,352` train, `2,947` test) of `561` smartphone motion features across `6` human activities. |
| **IMU** | Inertial Measurement Unit | Motion sensor (accelerometer + gyroscope) that measures linear acceleration and angular velocity. |
| **WNS** | Worst Negative Slack | Timing safety margin in nanoseconds (`ns`) for the slowest setup path; `WNS >= 0 ns` means the circuit passes at `100 MHz` (`+0.439 ns` achieved). |
| **TNS** | Total Negative Slack | Sum of timing violations across all failing paths; `0.000 ns` means zero paths violate timing. |
| **WHS** | Worst Hold Slack | Timing safety margin for hold checks (`+0.037 ns` achieved, meaning no hold violations). |
| **Fmax** | Maximum Clock Frequency | Fastest clock rate the implemented PL circuit can safely run at (`104.59 MHz`, above our `100.00 MHz` target). |
| **UART** | Universal Asynchronous Receiver-Transmitter | Serial port over USB (`J14`, `115200 8N1`) used by the ARM PS to print results and accept `@JSON` commands from a laptop. |
| **JTAG** | Joint Test Action Group | Debug and programming interface (`J17` port on ZedBoard) used by `xsdb` / Vivado Hardware Manager to load `.bit` and `.elf` files. |
| **XDC** | Xilinx Design Constraints | Constraint file (`vivado/xdc/zedboard_ps4.xdc`) mapping FPGA pins (`SW0`, `LD[7:0]`, `BTN`) and timing exceptions. |
| **Tcl** | Tool Command Language | Scripting language used to automate Vivado IP packaging, block design creation, synthesis, implementation, and checks (`vivado/tcl/*.tcl`). |
| **.mem** | Hexadecimal Memory Initialization File | Plain hex text file loaded via `$readmemh` in Verilog simulation and Vivado synthesis to initialize BRAM weights and biases. |
| **.coe** | Xilinx Coefficient File | Vivado IP memory initialization file format generated alongside `.mem` files in `golden/vectors/`. |
| **.mem/.coe** | BRAM Initialization Formats | Text formats (`golden/vectors/*.mem`, `*.coe`) that pre-load neural weights, biases, and shift amounts into FPGA memory. |
| **bitstream** | FPGA Configuration Binary (`.bit`) | Compiled hardware image (`reports/ps4_system_wrapper.bit`) programmed onto the Zynq PL fabric. |
| **testbench** | Self-Checking Simulation Harness | Non-synthesizable Verilog or C++ program (`tb/tb_*.v`, `tb/verilator_main.cpp`) that feeds inputs to hardware and checks outputs automatically. |
| **golden model** | Reference Software Model | Trusted Python fixed-point implementation (`golden/bitserial_ref.py`) defining the exact expected integer result for every sample. |
| **bit-exact** | Bit-for-Bit Identical Output | Hardware and software produce the exact same integer activations, logits, and predicted class (`0` mismatches across `2,947 x 2` samples). |
| **accumulator** | Running Sum Register | Signed `26-bit` register inside each PE that holds the partial dot-product sum across all `561` or `64` inputs without overflow. |
| **bit-plane** | Single-Bit Slice Across Weights/Inputs | Taking bit `b` (`0..B-1`) of an input activation and adding `weight << b` only when that bit equals `1`. |
| **sign plane** | Most Significant Signed Bit-Plane | The final bit-plane (`b = B - 1`) of a signed two's-complement input (FC1), where the PE subtracts `weight << (B - 1)` instead of adding. |
| **edge AI** | Edge Artificial Intelligence | Running machine-learning inference directly on a small local device (like a wearable or FPGA) rather than sending data to cloud servers. |
| **HIL** | Hardware-in-the-Loop | Testing live hardware (or a protocol-exact mock via `tools/hil_test.py`) connected over serial/JTAG against known test vectors. |
| **OOC** | Out-of-Context Synthesis | Synthesizing and routing one sub-module alone in Vivado (`compare_mac_vivado.tcl`) to compare fair PE LUTs and dynamic power vs MAC baselines. |
| **STE** | Straight-Through Estimator | A QAT training trick that rounds values in the forward pass while letting smooth gradients pass backward during training. |
| **CDC** | Clock Domain Crossing | Moving a signal safely across clock/asynchronous boundaries; `SW0` uses a 2-flip-flop (`2-FF`) synchronizer to avoid metastability. |
| **VCD** | Value Change Dump | Standard waveform log (`docs/waveforms/ps4_system_demo.vcd`) recording signal transitions over simulation time. |
| **ELF / BOOT.BIN / XSA** | Vitis Software & Boot Images | `ps4_demo_app.elf` (ARM program), `BOOT.BIN` (SD-card image combining FSBL [`First Stage Boot Loader`], `.bit`, and `.elf`), and `ps4_system_wrapper.xsa` (Vivado hardware handoff). |
