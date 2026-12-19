"""
What is this file?
Step 1 of the Golden Model pipeline: downloads/loads and validates the UCI HAR
(University of California Irvine Human Activity Recognition) dataset.

Why it exists:
Keeps dataset acquisition and shape/label verification isolated and repeatable.

How to run:
  python3 golden/01_get_data.py

Inputs:
  golden/data/UCI HAR Dataset/ (auto-downloaded if missing)
Outputs:
  Verified train (7352 x 561) and test (2947 x 561) arrays printed with PASS/FAIL.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, N_IN1, N_TEST, N_TRAIN
from dataset import load_uci_har


def main() -> int:
    x_train, y_train, x_test, y_test = load_uci_har(DATA_DIR)
    assert x_train.shape == (N_TRAIN, N_IN1), f"Bad train shape {x_train.shape}"
    assert x_test.shape == (N_TEST, N_IN1), f"Bad test shape {x_test.shape}"
    assert set(y_test.tolist()) == {0, 1, 2, 3, 4, 5}, "Missing activity classes"
    print(f"PASS: UCI HAR verified train={x_train.shape}, test={x_test.shape}, classes=0..5")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
