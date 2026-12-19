# Start Here — PS 4: MAC-Free Bit-Serial Neural Engine

**What is this file?** This is a short, friendly map of the whole project and which file to read next.

## What this project does (in 3 short sentences)
We built a tiny AI brain that guesses what a person is doing — walking, walking upstairs, walking downstairs, sitting, standing, or laying — from phone motion-sensor numbers.
It runs on a **ZedBoard** chip called an **FPGA** (Field-Programmable Gate Array, a chip you wire with code instead of only running a CPU program).
Instead of using normal hardware multipliers, it does all the math with simple bit shifts and additions so it uses **0 DSP48E1** (Digital Signal Processing block, a built-in hardware math/multiply slice inside the Xilinx chip) slices.

## Who built it
- **PRIYANRAJ J** (`CCE25020`) — AI model, number shrinking, and **ARM** (Advanced RISC Machine, the processor core inside the ZedBoard) C software.
- **MAHADEVAN MS** (`CCE25004`) — hardware **Verilog** (a hardware description language used to describe digital circuits) modules and simulation tests.
- Event: Zed Rush (DREAM, Amrita Chennai), 19–20 Dec 2026.

## The big headline numbers (verified in saved reports)
- **Zero multipliers:** `0 / 220` DSP48E1 slices used in **Vivado** (Xilinx/AMD FPGA design tool) 2026.1 post-implementation (`reports/summary.json`).
- **Tiny chip footprint:** `2,879 / 53,200` **LUT** (Look-Up Table, small programmable logic block) slices (`5.41%`) and `2,701 / 106,400` **FF** (Flip-Flop, 1-bit memory register) slices (`2.54%`) for the full system; `24.5 / 140` **BRAM** (Block Random Access Memory, on-chip memory block) tiles (`17.5%`).
- **Meets 100 MHz clock:** **WNS** (Worst Negative Slack, extra spare time before a signal is too late; `>= 0` means pass) is **`+1.413 ns`**, maximum speed **Fmax** (Maximum Clock Frequency) is **`116.46 MHz`**, `0` latches, `0` **DRC** (Design Rule Check) errors.
- **Two speeds with one switch (`SW0`):**
  - `8-bit` mode (`SW0 = 1`): `94.88%` accuracy (`2,796 / 2,947`), `19,106` clock cycles (`191.06 us` at 100 MHz, from first input word to done).
  - `4-bit` mode (`SW0 = 0`): `95.22%` accuracy (`2,806 / 2,947`), `9,874` clock cycles (`98.74 us` at 100 MHz) — **`1.935x` faster end-to-end** (`1.991x` compute+post, `2.000x` pure compute).
- **Exact match:** `0` mismatches across all `2,947` test samples in both `8-bit` and `4-bit` modes (`5,894` inferences total).
- **Live ZedBoard + Vitis 2026.1 HIL verified (`reports/hil.json`, `COM14`):** `50/50` hardware vectors bit-exact (`0` mismatches, `0` DSP48E1); PL `191.0 us` (`8b`) / `98.7 us` (`4b`) vs. ARM Cortex-A9 `-O2` C (`sw/main.c`) `232.7 us` / `233.0 us` = **`1.22x`** (`8b`) & **`2.36x`** (`4b`) PL speedup (`196.6 us` / `104.3 us` end-to-end `DMA + PL`). Standalone C/PS/PL Vitis benchmarks documented in [VITIS_PS_PL_C_BENCHMARKS.md](VITIS_PS_PL_C_BENCHMARKS.md).

## Read the docs in this order
1. [01_GLOSSARY_FULL_FORMS.md](01_GLOSSARY_FULL_FORMS.md) — Every abbreviation explained in one plain line.
2. [02_PROBLEM_STATEMENT_CHECKLIST.md](02_PROBLEM_STATEMENT_CHECKLIST.md) — Every rule and whether it is done or pending.
3. [03_ARCHITECTURE.md](03_ARCHITECTURE.md) — Block diagram and the 5 hardware modules.
4. [04_HOW_IT_WORKS_SIMPLE.md](04_HOW_IT_WORKS_SIMPLE.md) — How bit-serial math works with a tiny hand example.
5. [05_PS_PL_PARTITION.md](05_PS_PL_PARTITION.md) — What runs on the ARM CPU vs. what runs in FPGA logic.
6. [06_TEAM_PLAN.md](06_TEAM_PLAN.md) — Who owned each part and our review milestones.
7. [07_VERIFICATION.md](07_VERIFICATION.md) — All tests we ran, plus honest warnings.
8. [08_RESULTS_AND_BENCHMARKS.md](08_RESULTS_AND_BENCHMARKS.md) — Auto-generated numbers table from JSON reports (built by `tools/gen_docs.py`).
9. [09_JUDGE_QA.md](09_JUDGE_QA.md) — 20 likely judge questions with crisp 2-sentence answers.
10. [10_HARDWARE_BRINGUP.md](10_HARDWARE_BRINGUP.md) — Step-by-step physical ZedBoard hookup guide.

## Extra helper docs
- [CYCLE_COUNT.md](CYCLE_COUNT.md) — Why you will see `19,106` (end-to-end), `18,544` (compute+post only), `18,464` (pure compute), and `18,291` (waveform cursor snapshot) in different places.
- [BASELINE.md](BASELINE.md) — Exact baseline test results recorded on this Linux host before doc edits.
- [RUN_ON_LAB_PC.md](RUN_ON_LAB_PC.md) — How to regenerate `.bit`, `.xsa`, `.elf`, and `BOOT.BIN` on the lab PC with Vivado/Vitis.
- [PROTOCOL.md](PROTOCOL.md) — Commands sent over the ZedBoard USB-serial cable.
