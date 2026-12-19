# Proof 06 — Dynamic Precision Scaling (`SW0`) 4-bit vs 8-bit Cycles & Accuracy

- **Cycle Definition (`docs/AUDIT.md`):** `First accepted AXI4-Stream beat to done_pulse (zero-stall AXIS)`.
- **8-bit (`SW0=1`, `W8A8`):** `19106` cycles (`191.06 us` @ 100 MHz), Test Accuracy = **`94.8761%`** (`2,796 / 2,947`).
- **4-bit (`SW0=0`, `W4A4`):** `9874` cycles (`98.74 us` @ 100 MHz), Test Accuracy = **`95.2155%`** (`2,806 / 2,947`).
- **Speedup:** `1.935x` end-to-end (incl. shared `562`-cycle AXI-Stream RX), `1.991x` compute+post, `2.000x` pure bit-plane compute.
