"""
What is this file?
Step 2 of the Golden Model pipeline: trains (or validates) the floating-point
561 -> 64 -> 6 Multi-Layer Perceptron (MLP) baseline on UCI HAR.

Why it exists:
Establishes the full-precision Float32 teacher accuracy benchmark before fixed-point
Quantization-Aware Training (QAT).

How to run:
  python3 golden/02_train_float.py [--retrain]

Inputs:
  golden/data/UCI HAR Dataset/ and golden/results.json
Outputs:
  Prints Float32 baseline accuracy and PASS/FAIL status.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, RESULTS_JSON_PATH, load_json


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrain", action="store_true", help="Run fresh 80-epoch Float32 training")
    args = parser.parse_args()

    if args.retrain or not RESULTS_JSON_PATH.exists():
        from dataset import load_uci_har
        from train_quantize import train_float_mlp
        x_train, y_train, x_test, y_test = load_uci_har(DATA_DIR)
        _, float_acc = train_float_mlp(x_train, y_train, x_test, y_test, epochs=80)
        pct = float_acc * 100.0
    else:
        pct = float(load_json(RESULTS_JSON_PATH)["accuracy_pct"]["float32"])

    assert pct >= 90.0, f"Float32 accuracy {pct:.2f}% below 90%"
    print(f"PASS: Float32 561->64->6 MLP test accuracy = {pct:.2f}%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
