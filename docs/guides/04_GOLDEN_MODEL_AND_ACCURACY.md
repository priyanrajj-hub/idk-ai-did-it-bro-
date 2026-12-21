# 04 · Golden Model, Quantization, 26-bit Proof & Accuracy

Source scripts live in [`golden/`](../../golden/) (`run_golden.py`, `bitserial_ref.py`, `train_quantize.py`, `export_artifacts.py`, `test_golden.py`). Machine-readable output: [`golden/results.json`](../../golden/results.json).

---

## 1. Dataset & Neural Network Topology

- **Dataset:** **UCI HAR** (University of California Irvine Human Activity Recognition) — **`7,352` training** vectors and **`2,947` test** vectors, `561` features, `6` activity classes.
- **Model:** `561 → 64 (ReLU) → 6` **Multi-Layer Perceptron (MLP)**.
- **Quantization:** PyTorch **Quantization-Aware Training (QAT)** with Straight-Through Estimator (**STE**) constrained strictly to **power-of-two scales**, so requantization in hardware is a pure **arithmetic right-shift (`>>>`)** with zero multipliers!

---

## 2. Full Test-Set Accuracy (`N = 2,947`, Official Split)

| Model | Input Shift Scale | Layer Shifts `(FC1, FC2)` | Correct / `2,947` | Test Accuracy |
|---|---|---|---|---|
| **Float32 MLP** (baseline) | — | — | `2,790 / 2,947` | **`94.67%`** |
| **W8A8** (`8-bit`, `SW0 = 1`) | `2⁷` (`x_shift_scale = 7`) | `(11, 7)` | `2,796 / 2,947` | **`94.88%`** *(target ≥ 92%)* |
| **W4A4** (`4-bit`, `SW0 = 0`) | `2³` (`x_shift_scale = 3`) | `(7, 3)` | `2,806 / 2,947` | **`95.22%`** |

![Float32 vs W8A8 vs W4A4 Accuracy](../charts/bench_accuracy.png)

> **Honest statistical note:** `W4A4` scores `10` samples higher than `W8A8` on `2,947` test samples. With `±0.8%` binomial sampling uncertainty (`95%` confidence near `95%`), that gap is **within noise** — we do **not** claim 4-bit is universally more accurate than 8-bit.

---

## 3. 26-bit Signed Accumulator Overflow Proof

- **Worst-case FC1 8-bit dot product:** $561 \times 128 \times 128 = \mathbf{9{,}191{,}424}$ (`24` magnitude bits + sign = `25` bits minimum).
- **Chosen accumulator width:** **`26-bit` signed** — range **`[-33,554,432, +33,554,431]`** (`3.65×` safety margin above the theoretical worst case).
- **Measured maximum absolute accumulators on `2,947` test vectors:**
  - `W8A8`: `|acc1|_max = 337,081`, `|acc2|_max = 29,462`
  - `W4A4`: `|acc1|_max = 2,358`, `|acc2|_max = 95`

---

## 4. Exact Bit-Serial Hardware Reference & Exported Artifacts

[`golden/bitserial_ref.py`](../../golden/bitserial_ref.py) mirrors the Verilog loop bit-for-bit (LSB-first planes, MSB sign plane subtracted on signed FC1 inputs, 26-bit wrap-safe accumulation, ReLU, `>>>` shift, saturation, lowest-index ArgMax) and asserts **`0` mismatches** against `np.int64` matrix multiply across all `2,947` vectors in both modes (`pytest -v golden/test_golden.py`).

Exported artifacts:
- [`golden/vectors/`](../../golden/vectors/) — `.mem`/`.coe` BRAM weights, biases, shifts, full `2,947` input/label/prediction streams
- [`tb/vectors/`](../../tb/vectors/) — `mode8/` & `mode4/` 256-vector verification sets + [`tb/vectors/README.md`](../../tb/vectors/README.md)
- [`sw/model_data.h`](../../sw/model_data.h) — C header for the ARM Cortex-A9 PS
