# Cycle Count Explained (Why Numbers Differ Slightly)

**What is this file?** This explains the four cycle numbers you may see across reports and screenshots (`19,106` end-to-end, `18,544` compute + post only, `18,464` pure compute, and `18,291` waveform cursor snapshot) so there is zero confusion.

Abbreviations used here: **AXI4-Stream** / **AXIS** (streaming input bus), **DMA** (Direct Memory Access), **BRAM** (Block Random Access Memory), **FC1/FC2** (Fully Connected layer 1 and 2), **PE** (Processing Element, `P = 16`), **SW0** (slide switch 0).

## The Exact Formula (`golden/results.json`)
$$\text{Total Cycles} = \underbrace{562}_{\text{AXIS RX + handover}} + \underbrace{5}_{\text{prefetch}} + \underbrace{\left(\left\lceil\frac{64}{16}\right\rceil \cdot 561 + \left\lceil\frac{6}{16}\right\rceil \cdot 64\right)\cdot B}_{2{,}308 \cdot B\text{ pure compute}} + \underbrace{75}_{\text{FC2 post + drain}}$$

- Each input vector has `561` bytes packed into `141` 32-bit AXI4-Stream beats.
- At `100 MHz`, `1` cycle = `0.01 us` (`10 ns`).
- `B = 8` when `SW0 = 1` (**8-bit mode**); `B = 4` when `SW0 = 0` (**4-bit mode**).

## Side-by-Side Comparison Table

| What is measured | 8-bit (`B = 8`) | 4-bit (`B = 4`) | Ratio (`8b / 4b`) | Where it appears |
|---|---:|---:|---:|---|
| **End-to-end (official standard):** first accepted AXIS beat -> `done_pulse` (zero-stall) | **`19,106` cyc** (`191.06 us`) | **`9,874` cyc** (`98.74 us`) | **`1.935x`** | `reports/summary.json`, `reports/sim_results.json`, `golden/results.json`, `rtl/precision_ctrl_fsm.v` |
| **Compute + post-processing** (`rerun_pulse` with input already cached in BRAM; skips 562 RX cycles) | `18,544` cyc (`185.44 us`) | `9,312` cyc (`93.12 us`) | `1.991x` | `golden/results.json`, `docs/waveforms/waveform_4b_vs_8b.png` (pre-unification), older Review 1 text |
| **Pure PE compute only** (`2,308 × B`: FC1 `2,244 × B` + FC2 `64 × B`) | `18,464` cyc (`184.64 us`) | `9,232` cyc (`92.32 us`) | `2.000x` | `golden/results.json`, architecture formula |
| **`18,291` cycles (NOT a final latency!)** | mid-inference snapshot | — | — | Cursor placed inside FC2 ~253 cycles before `done_pulse` in an old Vivado XSim screenshot (see `docs/AUDIT.md`) |

## What if AXI-DMA stalls?
If `TVALID` drops low for `S` extra stall cycles after beat 0, our hardware counter (`0x0C CYCLE_COUNT`) automatically measures `19,106 + S` (8-bit) or `9,874 + S` (4-bit), matching real wall-clock time from beat 0 to `done_pulse`.

## One-line rule for judges
Always quote **`19,106` (`191.06 us`) vs. `9,874` (`98.74 us`), `1.935x` end-to-end** as our headline latency, and mention `1.991x` (`18,544` vs. `9,312`) only when talking about compute+post without input streaming.
