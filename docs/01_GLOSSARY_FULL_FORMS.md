# Glossary & Full Forms

**What is this file?** This is a simple dictionary that spells out every short word (abbreviation) used in this project in plain English.

| Term | Full form | One-line simple meaning |
|---|---|---|
| MAC | Multiply-ACcumulate | Multiply two numbers and add the answer to a running total (what normal AI chips do). |
| FPGA | Field-Programmable Gate Array | A chip whose internal wiring you design with code to build custom hardware. |
| PS | Processing System | The built-in ARM processor side of the Zynq chip that runs normal C software. |
| PL | Programmable Logic | The custom FPGA hardware side of the Zynq chip where our 5 Verilog modules live. |
| ARM | Advanced RISC Machine | The CPU core family (Cortex-A9 here) inside the ZedBoard's PS. |
| SoC | System on Chip | One single chip (Zynq-7000) that holds both a CPU (PS) and FPGA logic (PL). |
| DSP48E1 | Digital Signal Processing slice, 48-bit (7-series E1) | A hardwired multiplier/adder block inside the FPGA that our rules forbid us from using. |
| LUT | Look-Up Table | A tiny programmable table in FPGA logic that builds gates, shifters, and adders. |
| FF | Flip-Flop | A 1-bit memory element that saves a value on each clock tick. |
| BRAM | Block Random Access Memory | Built-in on-chip memory blocks used to store weights and activations. |
| RTL | Register-Transfer Level | Code style that describes how data moves between registers every clock cycle. |
| HDL | Hardware Description Language | A programming language (like Verilog) that describes electronic circuits, not CPU steps. |
| Verilog | Verilog HDL (IEEE 1364) | The hardware language used to write all 5 modules in `rtl/`. |
| FSM | Finite State Machine | A control circuit that steps cleanly through named states like `IDLE`, `FC1`, and `DONE`. |
| PE | Processing Element | One small math worker inside our parallel array (we have 16 PEs working together). |
| AXI | Advanced eXtensible Interface | A standard Xilinx/ARM bus protocol that lets blocks on the chip talk to each other. |
| AXI4-Stream | AXI version 4 Streaming interface (also `AXIS`) | A one-way pipe that streams input bytes into our hardware without needing addresses. |
| AXI4-Lite | AXI version 4 Lite interface | A simple address-based bus the ARM CPU uses to read and write our 9 control registers. |
| DMA | Direct Memory Access | A helper engine that copies input data from DDR3 memory straight into our hardware stream. |
| TVALID/TREADY/TLAST | Transfer Valid / Transfer Ready / Transfer Last | Three handshake wires on AXI4-Stream: sender has data, receiver can take it, last word of frame. |
| MLP | Multi-Layer Perceptron | A simple neural network made of stacked layers of weighted sums (`561 -> 64 -> 6` here). |
| ReLU | Rectified Linear Unit | A simple rule that turns negative numbers into `0` and leaves positive numbers alone. |
| ArgMax | Argument of the Maximum | Picks the index (`0..5`) of the largest class score as the final guessed activity. |
| QAT | Quantization-Aware Training | Training the AI while pretending numbers are small (4-bit or 8-bit) so accuracy stays high. |
| W8A8/W4A4 | 8-bit Weights & 8-bit Activations / 4-bit Weights & 4-bit Activations | Our two precision modes selected by switch `SW0`: accurate 8-bit or fast 4-bit. |
| LSB/MSB | Least Significant Bit / Most Significant Bit | The smallest-value rightmost bit (bit 0) and largest-value leftmost bit (sign bit in signed numbers). |
| UCI HAR | University of California, Irvine — Human Activity Recognition | Public dataset of 6 human activities measured by smartphone motion sensors (`561` features). |
| IMU | Inertial Measurement Unit | A motion sensor chip with an accelerometer (acceleration) and gyroscope (rotation). |
| WNS | Worst Negative Slack | Spare time left on the slowest signal path before a clock deadline; `>= 0 ns` means timing passed. |
| TNS | Total Negative Slack | Sum of all late-signal violations across the whole chip; `0.0 ns` means zero paths failed timing. |
| WHS | Worst Hold Slack | Spare time ensuring a signal does not change too quickly after a clock tick; `>= 0 ns` means pass. |
| Fmax | Maximum Clock Frequency | The fastest clock speed (in MHz) the built circuit can safely run at. |
| UART | Universal Asynchronous Receiver-Transmitter | Simple two-wire serial link used over the ZedBoard USB cable (`J14`) at `115200` baud. |
| JTAG | Joint Test Action Group | Debug and programming cable port (`J17`) used to load the FPGA bitstream and ARM program. |
| XDC | Xilinx Design Constraints | Text file telling Vivado which physical ZedBoard pins (`SW0`, LEDs, buttons) map to our signals. |
| Tcl | Tool Command Language | Scripting language used to automate Vivado builds and waveform views without clicking menus. |
| .mem/.coe | Memory hex file / Coefficient initialization file | Plain text files holding weights and test vectors loaded into BRAM and testbenches. |
| bitstream | FPGA configuration file (`.bit`) | The binary file that wires up the FPGA logic inside the ZedBoard. |
| testbench | Simulation test program (`tb/`) | Code that feeds fake inputs into a hardware module and checks outputs automatically. |
| golden model | Reference software model (`golden/`) | Our trusted Python implementation used to check that the hardware gets the exact same answer. |
| bit-exact | Bit-for-bit identical | Every single output bit and class guess matches the Python and C reference with zero errors. |
| accumulator | Running-sum register | A wide 26-bit register inside each PE that holds the total sum so it never overflows. |
| bit-plane | Single bit position across activations | One slice of bits (all bit 0s, then all bit 1s, etc.) fed one cycle at a time. |
| sign plane | Most significant bit-plane of a signed number | The top bit (`b = B-1`) of a signed two's-complement input; we subtract instead of add here. |
| edge AI | Edge Artificial Intelligence | Running AI locally on a small device like the ZedBoard instead of sending data to the cloud. |
| HIL | Hardware-in-the-Loop | Running automated tests directly against the real physical ZedBoard over USB serial. |
| SDF | Standard Delay Format | A timing file of real wire and gate delays used in post-implementation timing simulation. |
| OOC | Out-of-Context | Synthesizing one single module alone (without the whole Zynq SoC) to compare area and power fairly. |
| Q&A/RAG | Question & Answer / Retrieval-Augmented Generation | The judge chatbot that searches real project reports before answering a question. |
| STE | Straight-Through Estimator | A training trick that lets gradients pass through rounding steps during QAT. |
| Q1/Q8 | Quantized 1-bit / 8-bit notation (here QAT integer scales) | Compact shorthand for fixed-point/integer-bit formats where numbers use exact bit widths (`Q8` = 8-bit, `Q4` = 4-bit; Q1 = 1-bit). |
| MM2S | Memory-Mapped to Stream | AXI-DMA channel that reads input bytes from DDR3 RAM and sends them out on AXI4-Stream. |
| DRC | Design Rule Check | Automated Vivado check catching wiring, electrical, or memory mistakes before making a bitstream. |
| CDC | Clock Domain Crossing | Passing a signal safely between clocks (or from a human switch into a 100 MHz clock via 2 FFs). |
| VCD | Value Change Dump | Text waveform log saved by simulation tools so we can inspect signals over time. |
| ELF | Executable and Linkable Format | Compiled bare-metal C program (`ps4_demo_app.elf`) that runs on the ARM Cortex-A9 CPU. |
| XSA | Xilinx Support Archive | Hardware handoff file exported by Vivado so Vitis knows the chip addresses and peripherals. |
| BOOT.BIN | Zynq SD-card boot image | Single file copied to a microSD card so the ZedBoard boots our design standalone at power-on. |
| GPIO | General-Purpose Input/Output | Simple digital pins connected to the ZedBoard slide switches (`SW1..SW7`) and push buttons. |
| FC1/FC2 | Fully Connected layer 1 / layer 2 | The two neural layers in our `561 -> 64 -> 6` network. |
| RMSE | Root Mean Squared Error | Average size of numeric error between two vectors (smaller is better). |
| r | Pearson correlation coefficient (`mean_pearson_r`) | How closely two signal shapes move together (`1.0` is an exact shape match). |
| HP0/GP0 | High-Performance port 0 / General-Purpose port 0 | Two bridges linking ARM PS to FPGA PL: `HP0` moves DMA data fast; `GP0` accesses control registers. |
| SW0 | Slide switch 0 (pin `F22`) | Physical ZedBoard switch choosing `4-bit` (`0`) or `8-bit` (`1`) precision live. |
| LD0..LD7 | User LEDs 0 through 7 | Eight green lights on the ZedBoard showing predicted class, mode, match, busy, done, and `0-DSP`. |
