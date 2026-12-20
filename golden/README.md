**What is this file?** This guide explains the scripts inside `golden/`, the order to run them, and the files each script produces.

# Golden Reference Model (`golden/`)

This folder builds the exact integer math reference for the UCI HAR (University of California, Irvine Human Activity Recognition) MLP (Multi-Layer Perceptron) network (`561 -> 64 -> 6`). Every RTL (Register-Transfer Level) testbench and C baseline checks against these outputs.

## Script Run Order

Run the scripts from the repository root in this order:

1. **`golden/dataset.py`** — Downloads (if missing) and loads the UCI HAR dataset (`7,352` train rows, `2,947` test rows, `561` input features, `6` activity classes). Cached locally under `golden/data/` (gitignored). Official UCI download URLs: `https://archive.ics.uci.edu/ml/machine-learning-databases/00240/UCI%20HAR%20Dataset.zip` (primary) and `https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip` (fallback); expected archive SHA-256 (verified from the removed repo copy): `9e088d937d556da1a214abe14e38eb3d22783689146c38c3bf5ead59ce754843`.
2. **`golden/train_quantize.py`** — Trains the Float32 (32-bit floating-point) MLP baseline. Then runs QAT (Quantization-Aware Training) for both W8A8 (8-bit weights, 8-bit activations) and W4A4 (4-bit weights, 4-bit activations) using only power-of-two right shifts.
3. **`golden/bitserial_ref.py`** — Defines the hardware-exact integer reference model. Loops bit-plane by bit-plane (LSB, Least Significant Bit, first) using only shifts, adds, and MSB (Most Significant Bit) subtraction. Enforces the 26-bit signed accumulator range (`[-33,554,432, +33,554,431]`).
4. **`golden/export_artifacts.py`** — Writes the quantized weights, biases, shifts, test vectors, and the ARM C header (`sw/model_data.h`). Called automatically by `golden/run_golden.py`.
5. **`golden/run_golden.py`** — Runs steps 1–4 end-to-end. Asserts exact match between the PyTorch integer model, the fast vectorized batch math, and `bitserial_ref.py`. Writes `golden/results.json` and `golden/vectors/`.
6. **`golden/export_review1_vectors.py`** — Copies the first `256` vectors plus weights, biases, and shifts from `golden/vectors/` into the Review 1 layout under `tb/vectors/mode8/` and `tb/vectors/mode4/`.
7. **`golden/test_golden.py`** — Pytest suite checking accuracy thresholds, 26-bit overflow safety, cycle formulas (`19,106` / `9,874`), required export files, and exact agreement between `int64` matrix multiply and bit-serial shift-and-add/sub across all `2,947` test vectors in both 8-bit and 4-bit modes.

## What Each Output Contains

| Output Path | Produced By | Purpose |
|---|---|---|
| `golden/results.json` | `run_golden.py` | Full accuracy summary (`float32`, `w8a8`, `w4a4`), shift exponents, 26-bit accumulator proof, and cycle-count model. |
| `golden/vectors/weights_{8b,4b}_tiled.{mem,coe}` | `export_artifacts.py` | `2,308` packed 16-PE (Processing Element) weight words for BRAM (Block Random-Access Memory) initialization in simulation and Vivado. |
| `golden/vectors/w{1,2}_{8b,4b}.{mem,coe}` | `export_artifacts.py` | Unpacked FC1 (Fully Connected layer 1) and FC2 (Fully Connected layer 2) weights for reference checks. |
| `golden/vectors/biases_{8b,4b}.{mem,coe}` | `export_artifacts.py` | `80`-entry 26-bit signed bias ROM (Read-Only Memory) tables (`0..63` FC1, `64..69` FC2, `70..79` zero pad). |
| `golden/vectors/shifts.mem` | `export_artifacts.py` | Four power-of-two shift values: `shift1_8b`, `shift2_8b`, `shift1_4b`, `shift2_4b`. |
| `golden/vectors/test_x_{8b,4b}_all.mem` | `export_artifacts.py` | All `2,947 × 561` quantized test input features (8-bit signed hex). |
| `golden/vectors/test_pred_{8b,4b}_all.mem` | `export_artifacts.py` | Expected predicted class (`0..5`) for all `2,947` test vectors. |
| `golden/vectors/test_y_true_all.mem` | `export_artifacts.py` | Ground-truth UCI HAR labels (`0..5`) for all `2,947` test vectors. |
| `golden/vectors/golden_{h1,acc2}_{8b,4b}_300.mem` | `export_artifacts.py` | Intermediate FC1 ReLU (Rectified Linear Unit) and FC2 accumulator taps for the first `300` samples. |
| `golden/vectors/detailed_300_{8b,4b}.json` | `export_artifacts.py` | Detailed per-sample JSON dump for the first `300` vectors. |
| `tb/vectors/mode{8,4}/*` | `export_review1_vectors.py` | Compact `256`-sample vector packs matching `tb/vectors/README.md`. |
| `sw/model_data.h` | `export_artifacts.py` | Embedded C arrays (weights, biases, shifts, and `300` test vectors) for bare-metal ARM Cortex-A9 firmware (`sw/main.c`). |

## Quick Verification

```bash
python3 -m pytest -v golden/test_golden.py
```

Note: `golden/vectors/` and `sw/model_data.h` are already checked in. You only need to re-run `golden/run_golden.py` if you retrain or change quantization settings.
