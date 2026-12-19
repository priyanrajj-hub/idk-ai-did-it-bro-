# Testbench & Golden Vectors (`tb/vectors/`)

Generated from `golden/run_golden.py` and `golden/export_review1_vectors.py` for Review 1 & modular RTL verification (`mode8/` = W8A8 high-accuracy, `mode4/` = W4A4 fast mode). Full 2,947-vector testbench streams live in `golden/vectors/`.

## Directory Layout & File Formats

### Per-Mode Weights & Biases (`mode8/` and `mode4/`)
| File | Entries | Word Width | Signedness / Encoding | Description |
|---|---|---|---|---|
| `weights_tiled.mem` / `.coe` | `2,308` words | `mode8`: `128b` (`16 x 8b`)<br>`mode4`: `64b` (`16 x 4b`) | Signed two's complement per lane (`lane p` at `[p*B +: B]`) | Hardware BRAM layout: `0..2243` = FC1 (`4` tiles x `561` inputs), `2244..2307` = FC2 (`1` tile x `64` inputs, lanes `6..15` zero-padded). |
| `w1.mem` / `.coe` | `35,904` | `mode8`: `8b` hex (`2` digits)<br>`mode4`: `4b` hex (`1` digit) | Signed two's complement | Unpacked FC1 weight matrix (`64 x 561`, row-major). |
| `w2.mem` / `.coe` | `384` | `mode8`: `8b` hex (`2` digits)<br>`mode4`: `4b` hex (`1` digit) | Signed two's complement | Unpacked FC2 weight matrix (`6 x 64`, row-major). |
| `biases.mem` / `.coe` | `80` | `26b` masked (`7` hex digits, `0x03FFFFFF`) | Signed two's complement (`26b`) | Entries `0..63` = FC1 biases, `64..69` = FC2 biases, `70..79` = `0` pad. |
| `shifts.mem` | `4` | `5b` (`2` hex digits) | Unsigned integer `[0..31]` | Line `0`=FC1 8b (`11`), Line `1`=FC2 8b (`7`), Line `2`=FC1 4b (`7`), Line `3`=FC2 4b (`3`). |

### Golden Test Vectors (`256` UCI HAR Test Samples per Mode)
| File | Entries | Word Width | Signedness / Encoding | Description |
|---|---|---|---|---|
| `test_x_256.mem` | `256 x 561 = 143,616` | `8b` (`2` hex digits) | Signed two's complement (`[-128,127]` or sign-extended `[-8,7]`) | Quantized input vectors packed into `561` bytes per sample (little-endian `141` x `32b` beats on AXI-Stream). |
| `test_h1_256.mem` | `256 x 64 = 16,384` | `8b` (`2` hex digits) | **Unsigned** (`[0,255]` in 8b; `[0,15]` in 4b) | Expected post-ReLU, post-shift, saturated Layer-1 activations. |
| `test_acc2_256.mem` | `256 x 6 = 1,536` | `26b` (`7` hex digits, `0x03FFFFFF`) | Signed two's complement (`26b`) | Expected FC2 accumulators after bias add (prior to final shift & ArgMax). |
| `test_pred_256.mem` | `256` | `4b` (`1` hex digit, `0..5`) | Unsigned class ID | Expected golden hardware ArgMax prediction (`0..5`, lowest index wins ties). |
| `test_y_256.mem` | `256` | `4b` (`1` hex digit, `0..5`) | Unsigned class ID | Ground-truth UCI HAR activity label (`0..5`). |

### C Header for ARM PS
- `sw/model_data.h`: Exports `PS4_W1_8B`, `PS4_W2_8B`, `PS4_B1_8B`, `PS4_B2_8B`, `PS4_W1_4B`, `PS4_W2_4B`, `PS4_B1_4B`, `PS4_B2_4B`, shifts, and `PS4_NUM_DEMO_VECTORS = 300` test inputs & golden predictions.
