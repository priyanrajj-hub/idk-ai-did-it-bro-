# Golden Reference Model (`golden/`)

> **What is this directory?** The Python fixed-point reference software that trains, quantizes, verifies bit-exactness, and exports memory files (`.mem`, `.coe`, and `sw/model_data.h`) for the Digilent ZedBoard FPGA hardware.

## Execution Order (Single-Job Scripts)

| Order | Script | What It Does | Output / Pass Check |
|---:|---|---|---|
| 1 | `01_get_data.py` | Downloads/verifies the **UCI HAR** (`University of California Irvine Human Activity Recognition`) dataset (`7,352` train, `2,947` test, `561` features, `6` classes) | Confirms array shapes & labels `0..5` |
| 2 | `02_train_float.py` | Verifies (or re-trains with `--retrain`) the Float32 `561 -> 64 -> 6` **MLP** (`Multi-Layer Perceptron`) | `Float32 = 94.67%` (`PASS`) |
| 3 | `03_quantize.py` | Verifies **QAT** (`Quantization-Aware Training`) power-of-two integer models (`W8A8` and `W4A4`) | `8-bit` & `4-bit` bounds checked (`PASS`) |
| 4 | `04_reference_plain_int.py` | Runs standard 64-bit integer matrix multiplication (`np.int64`) across all `2,947` test samples | Computes baseline integer predictions |
| 5 | `05_reference_bit_serial.py` | Runs exact shift-and-add/subtract **bit-plane** model (`LSB` first, sign plane subtracted, `26-bit` **accumulator**) across all `2,947 x 2` samples | **`0` mismatches** vs script `04` (`PASS`) |
| 6 | `06_export_vectors.py` | Verifies all exported `.mem`/`.coe`/test vectors (`tb/vectors/`) and `sw/model_data.h` | All required hardware files present (`PASS`) |
| 7 | `07_cycle_model.py` | Computes exact clock-cycle breakdown `ceil(N_out/16) * N_in * B + overhead` | `18,544` (`8b`) vs `9,312` (`4b`), `1.991x` (`PASS`) |
| 8 | `08_run_all_checks.py` | Executes `01..07` sequentially and updates `golden/results.json` | Single-command full golden verification |

- Shared constants and hex loaders live in `golden/common.py`.
- Pytest suite: `python3 -m pytest golden/test_golden.py`
