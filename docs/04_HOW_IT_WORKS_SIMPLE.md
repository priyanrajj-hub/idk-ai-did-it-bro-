# How Bit-Serial Math Works in Plain English — PS 4

> **What is this file?** A simple step-by-step walkthrough of shift-and-add multiplication, negative sign-plane subtraction, why a 26-bit accumulator never overflows, 8-bit vs 4-bit modes, ReLU, and ArgMax.

---

## 1. The Core Trick: Multiplying Without a Multiplier (`3 x 11 = 33`)
Think about multiplying by hand. You do not need a hardware **MAC** (`Multiply-Accumulate`) or **DSP48E1** (`Digital Signal Processing 48-bit slice`) circuit if you inspect the input activation **one bit at a time** (**bit-plane**), starting from the **LSB** (`Least Significant Bit`, rightmost bit):

Let **`weight = 3`** and **`activation = 11`**.
In binary, `11` is **`1011`** (`8 + 0 + 2 + 1`).

| Step (Bit-Plane `b`) | Bit Value of `11` (`1011`) | Hardware Action (`weight << b`) | Running Accumulator (`acc`) |
|---:|:---:|---|---:|
| Start | — | Clear register | `0` |
| `b = 0` (`1`s place) | `1` | **Add** `3 << 0 = +3` | `0 + 3 = 3` |
| `b = 1` (`2`s place) | `1` | **Add** `3 << 1 = +6` | `3 + 6 = 9` |
| `b = 2` (`4`s place) | `0` | **Skip** (bit is `0`, add nothing) | `9` |
| `b = 3` (`8`s place) | `1` | **Add** `3 << 3 = +24` | `9 + 24 = 33` |

**Result: `33` — exact!** Every `<< b` left-shift is just wiring inside **LUTs** (`Look-Up Tables`), and the **PE** (`Processing Element`) only needs one adder!

---

## 2. Negative Inputs: Sign-Plane Subtraction
Sensor features in Layer 1 (`FC1`, `561 -> 64`) can be negative (`[-128, +127]` in 8-bit or `[-8, +7]` in 4-bit). Computers store negative numbers in **two's complement**, where the **MSB** (`Most Significant Bit`, bit `b = B - 1`, called the **sign plane**) has a **negative** place value (`-2^(B-1)`).

Take `weight = 3` and `activation = -5` (`1011` in 4-bit signed binary: `-8 + 0 + 2 + 1 = -5`):
- `b = 0` (`1`): **Add** `+3` (`acc = 3`)
- `b = 1` (`1`): **Add** `+6` (`acc = 9`)
- `b = 2` (`0`): **Skip** (`acc = 9`)
- `b = 3` (`1`, **sign plane!**): **Subtract** `3 << 3 = -24` (`acc = 9 - 24 = -15`)

**Result: `-15` — exact!**
- In **FC1** (`layer_sel = 0`), `sign_plane = 1` only on `b = B - 1`, so the PE subtracts.
- In **FC2** (`layer_sel = 1`), inputs come from **ReLU** (`Rectified Linear Unit`), so they are always `>= 0` (unsigned). Therefore `sign_plane = 0` and all `B` bit planes are added!

---

## 3. Why a 26-Bit Accumulator Never Overflows (Proof)
Each PE keeps a running total (**accumulator**) across all `561` input features. How big can that sum ever get in **8-bit mode (`W8A8` [`8-bit Weights, 8-bit Activations`])?**

1. Most extreme signed 8-bit input or weight: `-128`.
2. Worst-case single product: `128 * 128 = 16,384` (`2^14`).
3. Worst-case sum across all `561` inputs:
   $$561 \times 16{,}384 = 9{,}191{,}424$$
4. Check bit-width powers of two:
   $$2^{23} = 8{,}388{,}608 < 9{,}191{,}424 < 16{,}777{,}216 = 2^{24}$$
   A `25-bit` signed number holds up to `+/- 16,777,215` for the dot product alone.
5. Adding the Layer-1 bias needs extra headroom, so we choose **`26` bits signed**:
   - Range: **`[-33,554,432, +33,554,431]`** (`> 3.6x` larger than `9,191,424`).
   - Verified in `golden/results.json`: real observed maximum magnitude across all `2,947` test vectors is only **`337,081`** in 8-bit and **`2,358`** in 4-bit — completely overflow-free!

---

## 4. 8-Bit vs. 4-Bit Mode (`SW0`)
Our hardware reads a `16`-weight word from **BRAM** (`Block Random-Access Memory`) **once** per input feature and holds it fixed while `B` bit-planes tick by (`rtl/bit_serial_serializer_bram.v`):
- **8-bit mode (`SW0 = 1`, `W8A8`):** `B = 8` cycles per input -> `18,544` total cycles (`185.44 us` @ `100 MHz`), **`94.88%`** accuracy (`golden/results.json`).
- **4-bit mode (`SW0 = 0`, `W4A4` [`4-bit Weights, 4-bit Activations`]):** `B = 4` cycles per input -> `9,312` total cycles (`93.12 us` @ `100 MHz`), **`95.22%`** accuracy (`1.991x` faster!).
- **Why is 4-bit so accurate?** We used **QAT** (`Quantization-Aware Training`) with **STE** (`Straight-Through Estimator`) and gentle outlier control directly in integer-shift space (`golden/train_quantize.py`).

---

## 5. ReLU, Shift-Scaling, Saturation, and ArgMax (`rtl/post_proc_argmax.v`)
After all inputs finish for a tile of 16 neurons:
1. **Bias Add:** Add the neuron's `26-bit` trained bias (`27-bit` signed sum).
2. **ReLU (FC1 only):** If the sum is negative, force it to `0`.
3. **Power-of-Two Right Shift (`>>>`):** Instead of multiplying by a floating-point scale, divide by `2^shift` using wiring (`shift1 = 11` for 8b / `7` for 4b; `shift2 = 7` for 8b / `3` for 4b).
4. **Saturate (Clamp):** Clamp FC1 outputs to `[0, 255]` (`8b`) or `[0, 15]` (`4b`), and FC2 class logits to `[-128, 127]` (`8b`) or `[-8, 7]` (`4b`).
5. **ArgMax (`Argument of the Maximum`):** Scan the `6` FC2 class scores (`0..5`) one per cycle. Update the winner only on strict `>` (`logit > max_logit`), so ties always pick the lowest class number deterministically.
