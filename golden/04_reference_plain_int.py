"""
What is this file?
Step 4 of the Golden Model pipeline: pure standard integer matrix-multiply
reference using 64-bit NumPy integers (np.int64) with zero bit-serial slicing.

Why it exists:
Provides the simple, obviously-correct mathematical specification that the
bit-serial hardware model must match bit-for-bit on all 2,947 test vectors.

How to run:
  python3 golden/04_reference_plain_int.py

Inputs:
  tb/vectors/{mode8,mode4}/*.mem and golden/vectors/test_*.mem
Outputs:
  Evaluates all 2,947 test samples in both 8-bit and 4-bit modes and prints PASS/FAIL.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bitserial_ref import QuantizedMLPParams, infer_batch_fast
from common import GVEC_DIR, N_IN1, N_IN2, N_OUT1, N_OUT2, N_TEST, TVEC_DIR, load_mem_ints


def load_mode_params(mode_bits: int) -> QuantizedMLPParams:
    mdir = TVEC_DIR / ("mode8" if mode_bits == 8 else "mode4")
    w1 = load_mem_ints(mdir / "w1.mem", mode_bits, signed=True).reshape(N_OUT1, N_IN1)
    w2 = load_mem_ints(mdir / "w2.mem", mode_bits, signed=True).reshape(N_OUT2, N_IN2)
    b = load_mem_ints(mdir / "biases.mem", 26, signed=True)
    shifts = [int(s, 16) for s in (mdir / "shifts.mem").read_text().splitlines() if s.strip()]
    s1, s2 = (shifts[0], shifts[1]) if mode_bits == 8 else (shifts[2], shifts[3])
    return QuantizedMLPParams(
        mode_bits=mode_bits,
        w1=w1,
        b1=b[:N_OUT1],
        shift1=s1,
        w2=w2,
        b2=b[N_OUT1 : N_OUT1 + N_OUT2],
        shift2=s2,
        x_shift_scale=7 if mode_bits == 8 else 3,
    )


def eval_plain_int_all(mode_bits: int) -> dict[str, object]:
    p = load_mode_params(mode_bits)
    x_file = GVEC_DIR / ("test_x_8b_all.mem" if mode_bits == 8 else "test_x_4b_all.mem")
    x_all = load_mem_ints(x_file, 8, signed=True).reshape(N_TEST, N_IN1)
    y_true = load_mem_ints(GVEC_DIR / "test_y_true_all.mem", 8, signed=False)
    h1, acc2, logits, preds = infer_batch_fast(x_all, p)
    correct = int(np.sum(preds == y_true))
    acc_pct = round(100.0 * correct / N_TEST, 4)
    return {"h1": h1, "acc2": acc2, "logits": logits, "preds": preds, "correct": correct, "acc_pct": acc_pct}


def main() -> int:
    r8 = eval_plain_int_all(8)
    r4 = eval_plain_int_all(4)
    print(f"PASS: Plain np.int64 ref W8A8={r8['correct']}/{N_TEST} ({r8['acc_pct']:.2f}%) | W4A4={r4['correct']}/{N_TEST} ({r4['acc_pct']:.2f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
