# ZedBoard USB-UART J14 Protocol Specification (`docs/PROTOCOL.md`)

**Physical Port:** Digilent ZedBoard `J14` (USB-UART bridge to `ps7_uart_1`)  
**Serial Framing:** `115200` baud, `8N1`, no flow control, LF (`\n`) or CR (`\r`) line terminated.  
**Shared Consumers:** `sw/main.c` (bare-metal ARM), `tools/hil_test.py` (`pyserial`), `judge_rag/public/index.html` (WebSerial), `app/server.py`.

---

## 1. Host -> ZedBoard Commands (ASCII Lines)

| Command | Arguments | Behavior |
|---|---|---|
| `status` (alias `STATUS`, `PING`) | none | Reads AXI4-Lite `STATUS`, `PREDICTION`, `TOTAL/CORRECT`, `CYC_4B_LAST`, `CYC_8B_LAST`, GPIO `SW[7:1]`, `BTN[4:0]` and emits JSON. |
| `regs` (alias `REGS`) | none | Dumps all 9 AXI4-Lite registers (`0x00..0x20`) in one JSON object. |
| `set mode <mode>` | `0` (4b), `1` (8b), or `sw0` | Sets AXI4-Lite `CTRL[2:1]` software precision override, or releases control back to physical slide switch `SW0`. |
| `infer idx <i> [mode]` (alias `RUN <i> [mode]`) | `i` in `0..299`, optional `mode` (`-1`, `0`, `1`) | Streams embedded `PS4_TEST_X_8B[i]` or `4B[i]` through AXI-DMA MM2S -> `ps4_bitserial_top`, runs `-O2` ARM C baseline on same vector timed by Cortex-A9 Global Timer, emits JSON. |
| `BOTH <i>` | `i` in `0..299` | Executes both 8-bit (`W8A8`) and 4-bit (`W4A4`) inferences sequentially on vector `i` and emits unified JSON. |
| `infer features <mode> <truth> <561 comma ints>` (alias `VEC ...`) | `mode` (`0`/`1`), `truth` (`0..5`), `561` signed ints (`[-128,127]` or `[-8,7]`) | Loads arbitrary host-supplied quantized feature vector into DMA TX buffer, runs PL + ARM C baseline, emits JSON. |
| `burst <N> [mode]` (alias `BURST <N> [mode]`) | `N` in `1..300`, optional `mode` | Runs `N` vectors back-to-back in PL + ARM baseline, reporting accuracy, parity, avg PL cycles, PL us, DMA+PL us, ARM us, speedup. |
| `sweep [mode]` (alias `SWEEP [mode]`) | optional `mode` (`-1`, `0`, `1`) | Runs all `300` embedded test vectors (`burst 300`). |

---

## 2. ZedBoard -> Host Line-Delimited `@JSON` Responses

Every command responds with a line prefixed by `@JSON ` followed by valid single-line JSON containing:

```json
{
  "cmd": "infer_idx",
  "idx": 0,
  "mode": 1,
  "truth": 4,
  "pred8": 4,
  "pred4": -1,
  "cycles8": 19106,
  "cycles4": 9874,
  "pl_cycles": 19106,
  "parity": true,
  "max_logit": 127,
  "logits": [-128, -98, -128, 32, 95, -128],
  "pl_us": 191.0,
  "dma_pl_us": 196.4,
  "arm_us": 684.2,
  "speedup": 3.5,
  "dsp": 0,
  "dsp0": 1,
  "leds": 212,
  "regs": {
    "status": "0x50530116",
    "prediction": "0x00017F44",
    "cycle_cnt": 19106,
    "total": 601,
    "correct": 574,
    "cyc4": 9874,
    "cyc8": 19106,
    "config": "0x0CF1C410"
  }
}
```

### Key Definitions
- `cycles8`, `cycles4`: Exact PL clock cycles (`@ 100 MHz`) from first accepted AXI4-Stream beat to `done_pulse` (`19,106` / `9,874` zero-stall).
- `parity`: `true` iff PL predicted class equals unaccelerated ARM C baseline predicted class (`pl_pred == arm_pred`).
- `pl_us`: Hardware PL latency (`cycles / 100.0`).
- `arm_us`: Measured ARM Cortex-A9 `-O2` integer C baseline latency from Cortex-A9 Global Timer (`XTime_GetTime`).
- `dsp`: Hardware DSP48E1 slice count (`0`), mirrored by `STATUS[4]` (`dsp0 = 1`).
