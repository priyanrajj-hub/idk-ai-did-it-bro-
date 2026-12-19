"""
What is this file?
Shared constants, file paths, bit-width definitions, and signed/unsigned hex
helpers used across every script under golden/ (Golden Reference Model).

Abbreviations:
- UCI HAR: University of California Irvine Human Activity Recognition dataset.
- MLP: Multi-Layer Perceptron (neural network with fully connected layers).
- PE: Processing Element (bit-serial shift-and-add hardware compute unit).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

GOLDEN_DIR = Path(__file__).resolve().parent
ROOT_DIR = GOLDEN_DIR.parent
DATA_DIR = GOLDEN_DIR / "data"
GVEC_DIR = GOLDEN_DIR / "vectors"
TVEC_DIR = ROOT_DIR / "tb" / "vectors"
SW_HEADER_PATH = ROOT_DIR / "sw" / "model_data.h"
RESULTS_JSON_PATH = GOLDEN_DIR / "results.json"

N_IN1 = 561
N_OUT1 = 64
N_IN2 = 64
N_OUT2 = 6
PE_COUNT = 16
ACC_BITS = 26
ACC_MIN = -(1 << (ACC_BITS - 1))
ACC_MAX = (1 << (ACC_BITS - 1)) - 1

N_TRAIN = 7352
N_TEST = 2947

CLASSES = [
    "WALKING",
    "WALKING_UPSTAIRS",
    "WALKING_DOWNSTAIRS",
    "SITTING",
    "STANDING",
    "LAYING",
]


def parse_signed_hex(hex_str: str, bits: int) -> int:
    """Convert two's-complement hex string of `bits` width into signed Python int."""
    val = int(hex_str.strip(), 16)
    sign_bit = 1 << (bits - 1)
    return val - (1 << bits) if (val & sign_bit) else val


def load_mem_ints(path: Path, bits: int, signed: bool = True) -> np.ndarray:
    """Load a one-entry-per-line hexadecimal `.mem` file into a 1-D int64 array."""
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if signed:
        vals = [parse_signed_hex(s, bits) for s in lines]
    else:
        vals = [int(s, 16) for s in lines]
    return np.array(vals, dtype=np.int64)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
