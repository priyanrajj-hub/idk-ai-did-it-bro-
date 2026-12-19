# ZedBoard USB-UART J14 Protocol Specification (`docs/PROTOCOL.md`)

**Physical Port:** Digilent ZedBoard `J14` (USB-UART bridge to `ps7_uart_1`)  
**Serial Framing:** `115200` baud, `8N1`, no flow control, LF (`\n`) or CR (`\r`) line terminated.  
**Shared Consumers:** `sw/main.c` (bare-metal ARM), `tools/hil_test.py` (`pyserial`), `judge_rag/public/index.html` (WebSerial), `app/server.py`.

---

## 1. Host -> ZedBoard Commands (ASCII Lines)

| Command | Arguments | Behavior |
|---|---|---|
| `PING` / `ping` | none | Lightweight health check returning `{"cmd":"PING","ok":true,"magic":"0x...","dsp":0,"dsp0":<0|1>,"sw0":<0|1>}` (does **not** return the full register dump like `status`). |
| `status` / `STATUS` | none | Reads AXI4-Lite `STATUS`, `PREDICTION`, `TOTAL/CORRECT`, `CYC_4B_LAST`, `CYC_8B_LAST`, GPIO `SW[7:1]`, `BTN[4:0]` and emits full `@JSON` status. |
| `regs` / `REGS` | none | Dumps all 9 AXI4-Lite registers (`0x00..0x20`) in one JSON object. |
| `help` / `HELP` | none | Prints one-line human command summary (plain text, not `@JSON`). |
| `set mode <mode>` / `SET MODE <mode>` | `0` (4b), `1` (8b), or `sw0`/`SW0`/`-1` | Sets AXI4-Lite `CTRL[2:1]` software precision override, or releases control back to physical slide switch `SW0`. |
| `infer idx <i> [mode]` (alias `RUN <i> [mode]`) | `i` in `0..299`, optional `mode` (`-1`, `0`, `1`) | Streams embedded `PS4_TEST_X_8B[i]` or `4B[i]` through AXI-DMA MM2S -> `ps4_bitserial_top`, runs `-O2` ARM C baseline on same vector timed by Cortex-A9 Global Timer, emits JSON. |
| `BOTH <i>` / `both <i>` | `i` in `0..299` | Executes both 8-bit (`W8A8`) and 4-bit (`W4A4`) inferences sequentially on vector `i` and emits unified JSON including nested `m8` and `m4` objects (`pred`, `arm_pred`, `cyc`, `pl_us_x10`, `arm_us_x10`, `spd_x10`). |
| `infer features <mode> <truth> <561 comma ints>` (alias `VEC ...`) | `mode` (`0`/`1`), `truth` (`0..5`), `561` signed ints (`[-128,127]` or `[-8,7]`) | Loads arbitrary host-supplied quantized feature vector into DMA TX buffer, runs PL + ARM C baseline, emits JSON. |
| `burst <N> [mode]` / `BURST <N> [mode]` | `N` in `1..300`, optional `mode` | Runs `N` vectors back-to-back in PL + ARM baseline, reporting accuracy, parity, avg PL cycles, PL us, DMA+PL us, ARM us, speedup. |
| `sweep [mode]` / `SWEEP [mode]` | optional `mode` (`-1`, `0`, `1`) | Runs all `300` embedded test vectors (`burst 300`). |

> **Case sensitivity note (`sw/main.c:468-547`):** Commands are checked in explicit lower/upper pairs (`PING`/`ping`, `STATUS`/`status`, `REGS`/`regs`, `HELP`/`help`, `set mode`/`SET MODE`, `BOTH`/`both`, `burst`/`BURST`, `sweep`/`SWEEP`), **not** arbitrary mixed case (and `infer idx`, `RUN`, `infer features`, `VEC` match only their exact shown case).

---

## 2. ZedBoard -> Host Line-Delimited `@JSON` Responses

Every JSON command responds with a line prefixed by `@JSON ` followed by valid single-line JSON.

> **ILLUSTRATIVE EXAMPLE ONLY — NOT MEASURED ON BOARD**  
> The `arm_us`, `dma_pl_us`, `speedup`, `logits`, `total`, `correct`, and register hex fields below are **made-up format examples only**. On-board ARM C timing and speedup are **`pending`** until `tools/hil_test.py` runs on a physical ZedBoard and writes `reports/hil.json`.

```json
{
  "note": "ILLUSTRATIVE EXAMPLE ONLY — NOT MEASURED ON BOARD",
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

### `PING` Lightweight Reply Example (Format Only)
```json
{"cmd":"PING","ok":true,"magic":"0x5053","dsp":0,"dsp0":1,"sw0":1}
```

### `BOTH <i>` Nested `m8` / `m4` Fields (`sw/main.c:515-526`, Format Only)
```json
{
  "note": "ILLUSTRATIVE EXAMPLE ONLY — NOT MEASURED ON BOARD",
  "cmd": "BOTH",
  "idx": 0,
  "truth": 4,
  "y_true": 4,
  "pred8": 4,
  "pred4": 4,
  "cycles8": 19106,
  "cycles4": 9874,
  "parity": true,
  "pl_us": 191.0,
  "arm_us": 684.2,
  "dsp": 0,
  "dsp0": 1,
  "m8": {"pred": 4, "arm_pred": 4, "cyc": 19106, "pl_us_x10": 1910, "arm_us_x10": 6842, "spd_x10": 35},
  "m4": {"pred": 4, "arm_pred": 4, "cyc": 9874, "pl_us_x10": 987, "arm_us_x10": 6842, "spd_x10": 69}
}
```

### Key Definitions
- `cycles8`, `cycles4`: Exact PL clock cycles (`@ 100 MHz`) from first accepted AXI4-Stream beat to `done_pulse` (`19,106` / `9,874` zero-stall).
- `parity`: `true` iff PL predicted class equals unaccelerated ARM C baseline predicted class (`pl_pred == arm_pred`).
- `pl_us`: Hardware PL latency (`cycles / 100.0`).
- `arm_us`: Measured ARM Cortex-A9 `-O2` integer C baseline latency from Cortex-A9 Global Timer (`XTime_GetTime`).
- `dsp`: Hardware DSP48E1 slice count (`0`), mirrored by `STATUS[4]` (`dsp0 = 1`).
