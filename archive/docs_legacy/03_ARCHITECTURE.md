# System Architecture (5 Hardware Modules)

**What is this file?** This shows the block diagram of the whole ZedBoard system and explains what each of our 5 FPGA modules does.

Visual exports already in `docs/`:
- PNG image: [block_diagram.png](block_diagram.png)
- SVG vector image: [block_diagram.svg](block_diagram.svg)
- Mermaid source: [block_diagram.mmd](block_diagram.mmd)

First-time abbreviations: **PS** (Processing System, ARM CPU), **PL** (Programmable Logic, FPGA hardware), **SoC** (System on Chip), **ARM** (Advanced RISC Machine Cortex-A9 CPU), **DMA** (Direct Memory Access), **MM2S** (Memory-Mapped to Stream), **HP0** (High-Performance AXI port 0), **GP0** (General-Purpose AXI port 0), **AXI4-Stream** (streaming bus with **TVALID**/**TREADY**/**TLAST** handshake wires), **AXI4-Lite** (simple register bus), **GPIO** (General-Purpose Input/Output), **UART** (Universal Asynchronous Receiver-Transmitter serial port), **BRAM** (Block Random Access Memory), **PE** (Processing Element), **MAC** (Multiply-ACcumulate), **FSM** (Finite State Machine), **LSB** (Least Significant Bit), **ReLU** (Rectified Linear Unit, turns negatives to zero), **ArgMax** (picks index of largest score), **FC1/FC2** (Fully Connected neural layer 1 and 2), **LUT** (Look-Up Table), **FF** (Flip-Flop), **DSP48E1** (hardware multiplier slice), **SW0** (slide switch 0), **LD[7:0]** (8 green ZedBoard LEDs).

## 1. Block Diagram

```mermaid
flowchart LR
  subgraph PS["ARM Cortex-A9 Processing System (PS)"]
    DDR["DDR3 Memory<br/>Test Vectors + Weights"]
    CPU["ARM Bare-Metal C<br/>Control + SW Baseline + UART (115200)"]
    DMA["AXI-DMA IP<br/>MM2S Stream Engine"]
    GPIO["AXI GPIO<br/>SW1..SW7 / BTNs"]
  end

  subgraph PL["Zynq-7000 Programmable Logic (PL @ 100 MHz, 0 DSP48E1)"]
    subgraph M5["5. AXI4-Lite & Live Demo IF (axi_demo_if)"]
      REGS["Reg File: CTRL, STATUS, PRED,<br/>CYCLES, 4B/8B CYCLES,<br/>TOTAL/CORRECT, 0-DSP48 Flag"]
      LEDS["ZedBoard LD[7:0]"]
    end

    subgraph M3["3. Dynamic Precision Controller (precision_ctrl_fsm)"]
      SW0["SW0 Sync<br/>0: 4b (B=4) | 1: 8b (B=8)"]
      FSM["Layer/Tile Sequencer<br/>IDLE -> LOAD -> FC1 -> POST1 -> FC2 -> POST2 -> DONE"]
    end

    subgraph M1["1. Bit-Plane Serializer & BRAM Ctrl (bit_serial_serializer_bram)"]
      AXIS["AXI4-Stream Slave<br/>TVALID / TREADY / TLAST"]
      ABRAM["Act BRAM<br/>561 x 8b (Input) + 64 x 8b (Hidden)"]
      WBRAM["Weight BRAM<br/>8b: 2308x128b | 4b: 2308x64b"]
      SER["LSB-First Bit-Plane Mux<br/>b = 0..B-1 (Holds W fixed B cyc)"]
    end

    subgraph M2["2. MAC-Free PE Array (bit_serial_pe_array)"]
      PE["16 Parallel PEs (P=16)<br/>(* use_dsp = 'no' *), Zero *<br/>26-bit Signed Accumulators<br/>Add/Sub (W << b) on Sign Plane"]
    end

    subgraph M4["4. Post-Proc & ArgMax (post_proc_argmax)"]
      BIAS["26b Signed Bias Add"]
      RELU["ReLU (FC1 only)"]
      SHIFT["Arith Right Shift (>>> s)"]
      SAT["Saturate (8b/4b)"]
      ARGMAX["6-Class Hardware ArgMax"]
    end
  end

  DDR -->|HP0| DMA
  CPU -->|GP0 AXI4-Lite| REGS
  CPU -->|GP0 AXI4-Lite| DMA
  DMA -->|AXI4-Stream 32b| AXIS
  SW0 --> FSM
  REGS --> FSM
  FSM --> SER
  FSM --> PE
  FSM --> BIAS
  ABRAM --> SER
  WBRAM -->|16 x 8b weights| PE
  SER -->|x_bit, plane_b, sign_en| PE
  PE -->|16 x 26b acc| BIAS
  BIAS --> RELU --> SHIFT --> SAT
  SAT -->|FC1 h_q| ABRAM
  SAT -->|FC2 logits| ARGMAX
  ARGMAX -->|pred_class| REGS
  FSM -->|cycles, done| REGS
  REGS --> LEDS
```

## 2. The 5 Core PL Modules (Simple Summary + Measured Size)

Sizes below come from `reports/vivado_impl_util_hier.rpt` (Vivado 2026.1 routed full SoC):

| # | File in `rtl/` | Plain-English job | LUTs | FFs | BRAM | DSP |
|---|---|---|---:|---:|---:|---:|
| 1 | `bit_serial_serializer_bram.v` | Receives 32-bit input beats over AXI4-Stream (4 bytes per beat), handles stalls, stores activations and weights in BRAM, sends 1 bit-plane at a time LSB-first. | `718` | `37` | `22 RAMB36 + 3 RAMB18` | `0` |
| 2 | `bit_serial_pe_array.v` | Runs 16 parallel PEs. Adds or subtracts `weight << plane_idx` when `x_bit == 1`. Uses 26-bit signed accumulators. No `*` operator anywhere. | `141` | `416` | `0` | `0` |
| 3 | `precision_ctrl_fsm.v` | Reads `SW0` safely through 2 FFs (or software override), steps through FC1 (4 tiles), Post1, FC2 (1 tile), Post2, and counts cycles from first AXI beat to `done_pulse`. | `283` | `68` | `0` | `0` |
| 4 | `post_proc_argmax.v` | Runs 2 pipeline stages: adds 26-bit bias, applies ReLU (FC1 only), arithmetic right-shifts (`>>>`), clamps to 8-bit or 4-bit range, writes hidden values back, picks largest of 6 FC2 scores. | `140` | `58` | `0` | `0` |
| 5 | `axi_demo_if.v` | Provides 9 AXI4-Lite registers (`0x00..0x20`) so the ARM CPU can start runs and read class/cycles/counters, and drives `LD[7:0]`. | `97` | `223` | `0` | `0` |
| — | **`ps4_core_0` total** | All 5 modules combined (Vivado merges a few shared LUTs, so parent total is slightly below sum of children) | **`1,376`** | **`802`** | **`22 RAMB36 + 3 RAMB18`** | **`0`** |
| — | **Full SoC total** | `ps4_core_0` + `axi_dma_0` (`456` LUT, `698` FF, `1 RAMB36`) + `axi_gpio_0` (`54` LUT) + AXI interconnects | **`2,879`** | **`2,701`** | **`24.5 BRAM36` equiv (`23 RAMB36 + 3 RAMB18`)** | **`0`** |

## 3. Small Code Notes to Know (Be Honest With Judges)
- `CONFIG_META[9:0]` (`0x20`) in `rtl/axi_demo_if.v`: the header comment on line 14 says `10'd16`, but the actual hardware on line 203 returns the live `rx_byte_cnt` counter.
- `STATUS[4]` (`dsp48_zero_flag`) and `leds[7]` are tied to constant `1'b1` in `rtl/axi_demo_if.v` (the real proof that DSP = 0 is the automated Vivado and Yosys build check).
- For `act_hid_mem`, `awready`/`wready`, and early `s_axis_tlast` hardening notes, see [07_VERIFICATION.md](07_VERIFICATION.md) and [09_JUDGE_QA.md](09_JUDGE_QA.md).
- For deeper register maps and bit widths, see [ARCHITECTURE.md](ARCHITECTURE.md).
