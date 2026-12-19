# ZedBoard UART `@JSON` Protocol & AXI4-Lite Control Map

> **What is this file?** The single source-of-truth contract shared across ZedBoard bare-metal C firmware (`sw/uart_json.c`), `tools/hil_test.py`, and the WebSerial frontend (`judge_rag/public/index.html`).

---

## 1. Physical Link & Framing
- **Connector:** Digilent ZedBoard **J14 (`USB-UART` / Cypress USB-UART bridge)**
- **Serial Settings:** **`115200` baud, `8N1`** (8 data bits, No parity, 1 stop bit), **no hardware flow control (`RTS/CTS = off`)**
- **Framing:** Line-delimited ASCII (`\n` terminated input commands; `@JSON {...}\r\n` machine-readable replies alongside optional human-readable console lines)

---

## 2. Memory-Mapped PS <-> PL Address Map (Vivado Block Design)

| Peripheral / Interface | Base Address | Bus Type | Purpose |
|---|---|---|---|
| **Custom Bit-Serial Core (`ps4_core_0`)** | **`0x4000_0000`** | AXI4-Lite (`S_AXI`) | Register control, mode override, cycle counters, 0-DSP48 telemetry |
| **AXI-DMA (`axi_dma_0`, MM2S)** | **`0x4040_0000`** | AXI4-Lite (`S_AXI_LITE`) -> `M_AXIS_MM2S` (`0x4040_0000`) | Streams `564`-byte (`141 x 32b`) input vector from DDR3 to `ps4_core_0` `s_axis` |
| **AXI GPIO (`axi_gpio_0`)** | **`0x4120_0000`** | AXI4-Lite (`S_AXI`) | Ch1 (`0x00`): `BTN[4:0]` (`C,D,L,R,U`); Ch2 (`0x08`): `SW[7:1]` (`7` slide switches) |
| **Zynq PS UART1 (`XUARTPS_0`)** | **`0xE000_1000`** | Internal AMBA | `115200 8N1` serial console over `J14` (`MIO 48..49`) |

---

## 3. Supported UART Commands (`sw/uart_json.c`)

Both uppercase short commands and human-readable aliases are supported:

| Command (or Alias) | Description | Key `@JSON` Reply Fields |
|---|---|---|
| `PING` | Verify board alive, magic `0x5053`, 0 DSP48 slices, live `SW0` | `cmd:"PING", ok:true, magic:"0x5053", dsp0:1, sw0, active_mode` |
| `STATUS` (or `status`) | Read live `SW0`, `SW[7:1]`, `BTN[4:0]`, last `pred`, counters, `cyc4`/`cyc8` | `cmd:"STATUS", magic, dsp0, sw0, active_mode, sw_hi, btns, pred, total, correct, cyc4, cyc8` |
| `REGS` (or `regs`) | Dump raw AXI4-Lite registers `0x00..0x20` + shift parameters | `cmd:"REGS", ctrl, status, prediction, cycle_cnt, total_cnt, correct_cnt, cyc_4b_last, cyc_8b_last, config_meta, rx_bytes` |
| `RUN <idx> [mode]` / `infer idx <idx> [mode]` | Stream vector `idx` (`0..299`) to PL (`mode`: `1`/`8b` or `0`/`4b`, default = live `SW0`) and run ARM baseline | `cmd:"RUN", idx, mode, y_true, truth, pl_pred, arm_pred, max_logit, logits:[6], pl_cycles, pl_us_x10, dma_pl_us_x10, arm_us_x10, spd_x10, leds, dsp0` |
| `BOTH <idx>` | Run sample `idx` in BOTH `8-bit (W8A8)` and `4-bit (W4A4)` on PL + ARM baseline | `cmd:"BOTH", idx, y_true, truth, pred8, pred4, cycles8, cycles4, parity, pl_us, arm_us, m8:{...}, m4:{...}, dsp0` |
| `MODE <0\|1\|4b\|8b\|auto>` / `set mode <...>` | Override `SW0` from software (`0`=4b, `1`=8b) or release back to physical switch (`auto`) | `cmd:"MODE", mode, override, sw0, hw_active_mode, dsp0` |
| `BURST <N> [mode]` / `burst <N>` | Run `N` (`1..300`) vectors on PL + ARM baseline and report accuracy & speedup | `cmd:"BURST", n, mode, correct, exact, arm_exact, avg_cyc, pl_us_x10, dma_pl_us_x10, arm_us_x10, spd_x10, dsp0` |
| `SWEEP [mode]` / `sweep` | Full `300`-vector sweep (`8-bit` + `4-bit` if mode omitted) | `cmd:"SWEEP", n:300, m8:{...}, m4:{...}, ratio_x100, dsp0` |
| `VEC <mode> <lbl> <561 ints>` / `infer features ...` | Stream a custom `561`-feature `int8` vector from UART -> DDR3 -> AXI-DMA -> PL | Same `@JSON` schema as `RUN` with `cmd:"VEC"` |

> **Unsolicited Hardware Events:** Flipping physical slide switches (`SW0`, `SW[7:1]`) or pressing pushbuttons (`BTNL`, `BTNU`, `BTND`, `BTNC`, `BTNR`) automatically runs inference and emits `@JSON` lines (`cmd:"SW0"`, `cmd:"GPIO_SW"`, `cmd:"BTNL"`, `cmd:"BTNU"`). WebSerial also polls `STATUS` periodically so `SW[7:0]` / `pred` / register changes stay synchronized even without button interrupts.
