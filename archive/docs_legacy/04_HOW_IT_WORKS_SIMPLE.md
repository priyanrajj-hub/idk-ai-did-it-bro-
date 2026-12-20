# How It Works — Plain-English Guide

**What is this file?** This explains bit-serial neural math, why it needs zero multipliers, and why 4-bit mode is nearly 2x faster than 8-bit mode, using tiny toy numbers.

Abbreviations used here: **MAC** (Multiply-ACcumulate), **PE** (Processing Element), **LSB** (Least Significant Bit, rightmost bit), **MSB** (Most Significant Bit, leftmost bit), **BRAM** (Block Random Access Memory), **ReLU** (Rectified Linear Unit), **ArgMax** (pick the biggest score), **QAT** (Quantization-Aware Training), **STE** (Straight-Through Estimator), **SW0** (slide switch 0), **FC1/FC2** (Fully Connected layer 1 and 2).

## 1. Normal AI Math vs. Our Bit-Serial Math
A normal AI layer multiplies an input `x` by a weight `w` and adds it to a running total (a **MAC**):
`total = total + x * w`

In hardware, a multiplier (`*`) is expensive. It uses a built-in DSP multiplier block or lots of logic gates.

Our trick is simple: **write the input `x` in binary**, and handle **one bit at a time** from right to left (**LSB**-first).

### Tiny example (unsigned 4-bit input)
Suppose `w = 5` and `x = 11`.
In binary, `11 = 1011₂ = 1×8 + 0×4 + 1×2 + 1×1`.

Instead of multiplying `11 × 5` in one big step, we loop over the 4 bits of `x` (`b = 0, 1, 2, 3`):
- `b = 0`: bit is **`1`** -> add `5 << 0` = `+5` (running total = `5`)
- `b = 1`: bit is **`1`** -> add `5 << 1` = `+10` (running total = `15`)
- `b = 2`: bit is **`0`** -> do nothing (running total = `15`)
- `b = 3`: bit is **`1`** -> add `5 << 3` = `+40` (running total = `55`)

Answer: **`55`**. And `11 × 5 = 55`!
No multiplier was used — only checking a single bit (`0` or `1`), shifting left (`<<`), and adding.

### What if `x` is negative? (Signed numbers)
In **FC1**, inputs can be negative (`-128..+127` in 8-bit, or `-8..+7` in 4-bit).
In standard signed binary (two's complement), the top bit (**MSB**, called the **sign plane**) has a **minus** weight!
- For `b = 0 .. B-2`: when the bit is `1`, **add** `w << b`.
- For `b = B-1` (sign plane): when the bit is `1`, **subtract** `w << b`.

Example: `x = -5` in 4-bit signed binary is `1011₂ = -8 + 0 + 2 + 1 = -5`.
With `w = 5`: `+5 + 10 + 0 - 40 = -25`. Exact!

In **FC2**, inputs come right after **ReLU**, so they are never negative (`0..255` or `0..15`). So FC2 simply adds on **all** `B` bit-planes.

## 2. Why we read weights only once per input
Our chip reads 16 weights from **BRAM** once for each input feature `i`, and holds them still for all `B` bit-plane cycles (`B = 8` or `B = 4`).
That saves memory reads and feeds **16 PEs** in parallel. Each PE computes one output neuron at a time.

## 3. Why scaling uses shifts instead of multipliers
After adding up all inputs and a bias, the number is huge (up to millions).
To shrink it back to 8-bit or 4-bit for the next layer, normal code multiplies by a decimal fraction.
We trained the model (**QAT** with **STE**) using only **powers of two** as scale factors!
Dividing by a power of two in hardware is just a right shift (`>>>`) — zero multipliers needed:
- `8-bit` mode (`W8A8`): input shift `7`, FC1 right-shift `11`, FC2 right-shift `7` (`golden/results.json`).
- `4-bit` mode (`W4A4`): input shift `3`, FC1 right-shift `7`, FC2 right-shift `3` (`golden/results.json`).

## 4. Why the 26-bit accumulator can never overflow
In worst-case 8-bit FC1, all `561` inputs are `128` magnitude and all weights are `128` magnitude:
`561 × 128 × 128 = 9,191,424`.
A **26-bit signed accumulator** holds `-33,554,432` to `+33,554,431`.
That is more than `3.6x` bigger than the worst possible sum!
In real UCI HAR tests, the largest observed magnitude was only `337,081` (`golden/results.json`).

## 5. Why 4-bit mode is ~2x faster than 8-bit mode
- **8-bit (`SW0 = 1`)** loops through **`8`** bit-planes per input -> `2,308 × 8 = 18,464` compute cycles.
- **4-bit (`SW0 = 0`)** loops through **`4`** bit-planes per input -> `2,308 × 4 = 9,232` compute cycles (**`2.000x` faster pure compute**).
- Including the shared 562-cycle input stream and 80 cycles of prefetch/post-processing: **`19,106` vs. `9,874` cycles (`1.935x` faster end-to-end)**.
See [CYCLE_COUNT.md](CYCLE_COUNT.md) for the exact breakdown.
