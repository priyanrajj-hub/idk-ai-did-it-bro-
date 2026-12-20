# Live Judge Demo Script (`docs/JUDGE_DEMO_SCRIPT.md`)

**Goal:** Show all **5 hardware rules**, live **`SW0` 4-bit / 8-bit switching**, **0 DSP48E1 proof**, and **bit-exact UCI HAR parity** cleanly without stalling. Acronyms: **PL** (Programmable Logic), **PS** (Processing System), **DSP48E1** (hardware multiplier slice), **WNS** (Worst Negative Slack), **UART** (Universal Asynchronous Receiver-Transmitter).

---

## 1. 60-Second Rapid Click Path (Zero-Hardware Backup or Live Browser)

1. Open **[`https://ps4-judge-rag.vercel.app`](https://ps4-judge-rag.vercel.app)** in Google Chrome / Microsoft Edge (or local `python app/server.py --port 8080`).
2. **Top Header (`0:00–0:10`):** Point out live loaded provenance (`0 / 220 DSP48E1`, `WNS +1.413 ns @ 100 MHz`, `HW == SW Bit-Exact (0 Mismatch across 2,947x2 RTL vectors)`).
3. **Workbench Tab (`0:10–0:30`):** Click **`Walk` -> `Sit` -> `Lay`**, then switch **`Mode (SW0)`** (`SW0=1 · 8-bit W8A8` `19,106` cyc vs `SW0=0 · 4-bit W4A4` `9,874` cyc). Point to the **Module 2 Bit-Plane PE Scope** showing LSB-first `ADD` steps and `SUB` on the MSB sign plane (`b=7` for FC1, disabled for unsigned FC2).
4. **Dataset & Matrix Tab (`0:30–0:45`):** Show the `2,947`-vector confusion matrices (`94.88%` 8-bit, `95.22%` 4-bit, `0` mismatches).
5. **Hardware & Code + Judge Q&A Tabs (`0:45–1:00`):** Show the OOC **Bit-Serial (`578` LUT / `0` DSP / `0.007 W`) vs. LUT-MAC (`1,537` LUT / `0.021 W`)** table and ask one RAG question (`"Why 0 DSP48?"` -> returns cited proof paths).

---

## 2. Full 3-Minute Live ZedBoard Demo Script

### Minute 1 — Problem, Zero-DSP Rule & Architecture
- **Do:** Hold up the powered **ZedBoard** (`12V J20` + single USB cable in `J14 UART`, microSD `BOOT.BIN` inserted, `LD13 POWER` green, `LD12 DONE` blue, **`LD7` lit**). Optionally show [`docs/board_evidence/demo_sw0_live_toggle.mp4`](board_evidence/demo_sw0_live_toggle.mp4) as recorded proof.
- **Say:** *"We implemented Problem Statement 4: a multiplier-free bit-serial neural accelerator for 6-class Human Activity Recognition (`561 -> 64 -> 6`) on the Digilent ZedBoard. Instead of hardware DSP multipliers, we stream each input activation least-significant-bit first across 16 parallel LUT carry-chain PEs, holding each weight word steady across all `B` bit planes. Both Vivado 2026.1 post-implementation and Yosys prove `0 / 220` DSP48E1 slices, `0` latches, and `WNS = +1.413 ns` at `100 MHz`."*

### Minute 2 — Live Hardware Switching (`SW0` & `WebSerial`)
- **Do:** Click **`Connect ZedBoard`** in Chrome -> select `COMx` (`Cypress USB2UART`, ensure `uart_capture.py` is closed).
- **Do:** Flip physical **`SW0` DOWN (`0`, 4-bit)** then **`UP` (`1`, 8-bit)** on the ZedBoard, and press **`BTND`** (`8b vs 4b`) or dial **`SW[7:1]`**.
- **Say:** *"When I flip `SW0` with zero reset or bitstream reload, Module 3 latches the precision at the next inference start: `19,106` clock cycles (`191.06 us`) in 8-bit mode drops to `9,874` cycles (`98.74 us`) in 4-bit mode — a `1.935x` end-to-end latency reduction (`2.000x` pure compute), while `LD[2:0]` updates the predicted activity on the board."*

### Minute 3 — Verification, MAC Comparison & Honest Trade-Offs
- **Do:** Switch to **Dataset & Matrix** & **Hardware & Code** tabs (or run `python tools/hil_test.py --samples 50` in terminal).
- **Say:** *"Every prediction is bit-exact against our Python golden model across all `2,947` UCI HAR test vectors in both modes (`5,894` inferences, `0` mismatches), plus routed post-implementation SDF timing simulation (`0` X-states). Compared out-of-context at 16 PEs, bit-serial uses `2.66x` fewer LUTs and `3.0x` lower dynamic power than a LUT-MAC baseline. For our software-only browser Live Hand IMU mode, we explicitly disclose `91.67%` 8b / `83.33%` 4b on 12 raw windows so it is never confused with the `95%` board pipeline."*
