"""
What is this file?
Step 5 of the Golden Model pipeline: hardware-exact bit-serial reference
(Least Significant Bit first bit-planes, negative sign plane subtracted,
26-bit accumulator, bias, ReLU, arithmetic shift, saturation, ArgMax).

Why it exists:
Proves across ALL 2,947 test vectors in BOTH 8-bit and 4-bit modes that
multiplier-free bit-serial shift-and-add arithmetic is 100% bit-exact against
standard integer matrix multiplication (zero mismatches).

How to run:
  python3 golden/05_reference_bit_serial.py

Inputs:
  golden/vectors/test_x_{8b,4b}_all.mem and tb/vectors/{mode8,mode4}/*.mem
Outputs:
  Prints bit-exact mismatch counts and exits non-zero if ANY vector differs.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bitserial_ref import ACC_MAX, ACC_MIN, QuantizedMLPParams, infer_sample_bitserial, post_process_layer
from common import GVEC_DIR, N_IN1, N_TEST, load_mem_ints

_spec = importlib.util.spec_from_file_location("ref04", Path(__file__).parent / "04_reference_plain_int.py")
assert _spec and _spec.loader
_ref04 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ref04)


def bitserial_layer_vectorized_all(
    x_mat: np.ndarray,
    weights: np.ndarray,
    bias: np.ndarray,
    n_bits: int,
    is_signed_in: bool,
) -> np.ndarray:
    """Bit-exact vectorized bit-plane shift-and-add/sub across all N samples."""
    mask = (1 << n_bits) - 1
    x_u = x_mat.astype(np.int64) & mask
    w_t = weights.astype(np.int64).T  # (N_in, N_out)
    acc = np.zeros((x_mat.shape[0], weights.shape[0]), dtype=np.int64)
    for b in range(n_bits):
        bit_plane = (x_u >> b) & 1  # (N_samples, N_in)
        term = (bit_plane @ w_t) << b
        if is_signed_in and b == n_bits - 1:
            acc -= term
        else:
            acc += term
        if int(acc.min()) < ACC_MIN or int(acc.max()) > ACC_MAX:
            raise OverflowError(f"26-bit accumulator bound exceeded during plane {b}")
    acc += bias.astype(np.int64)
    if int(acc.min()) < ACC_MIN or int(acc.max()) > ACC_MAX:
        raise OverflowError("26-bit accumulator bound exceeded after bias add")
    return acc


def verify_mode_all_2947(mode_bits: int) -> tuple[int, int]:
    p: QuantizedMLPParams = _ref04.load_mode_params(mode_bits)
    plain = _ref04.eval_plain_int_all(mode_bits)

    x_file = GVEC_DIR / ("test_x_8b_all.mem" if mode_bits == 8 else "test_x_4b_all.mem")
    x_all = load_mem_ints(x_file, 8, signed=True).reshape(N_TEST, N_IN1)
    gold_pred_file = GVEC_DIR / ("test_pred_8b_all.mem" if mode_bits == 8 else "test_pred_4b_all.mem")
    gold_preds = load_mem_ints(gold_pred_file, 8, signed=False)

    # 1. Exact bit-plane accumulation across ALL 2,947 vectors
    acc1 = bitserial_layer_vectorized_all(x_all, p.w1, p.b1, p.mode_bits, is_signed_in=True)
    h1_bs = post_process_layer(acc1, p.shift1, apply_relu=True, sat_min=0, sat_max=p.h_max)
    acc2_bs = bitserial_layer_vectorized_all(h1_bs, p.w2, p.b2, p.mode_bits, is_signed_in=False)
    logits_bs = post_process_layer(acc2_bs, p.shift2, apply_relu=False, sat_min=p.out_min, sat_max=p.out_max)
    preds_bs = np.argmax(logits_bs, axis=1)

    mismatches = int(np.sum(preds_bs != plain["preds"]))
    mismatches += int(not np.array_equal(h1_bs, plain["h1"]))
    mismatches += int(not np.array_equal(acc2_bs, plain["acc2"]))
    mismatches += int(not np.array_equal(logits_bs, plain["logits"]))
    mismatches += int(np.sum(preds_bs != gold_preds))

    # 2. Sample-by-sample unrolled hardware reference spot check across evenly spaced vectors
    for idx in range(0, N_TEST, 10):
        tap = infer_sample_bitserial(x_all[idx], p)
        if not np.array_equal(tap["h1"], h1_bs[idx]) or not np.array_equal(tap["acc2"], acc2_bs[idx]) or tap["pred"] != int(preds_bs[idx]):
            mismatches += 1

    if mismatches != 0:
        raise AssertionError(f"Mode {mode_bits}b had {mismatches} mismatches!")
    return int(plain["correct"]), mismatches


def main() -> int:
    c8, m8 = verify_mode_all_2947(8)
    c4, m4 = verify_mode_all_2947(4)
    print(f"PASS: Bit-serial ref == np.int64 on ALL {N_TEST}x2 vectors | W8A8={c8}/{N_TEST} (mismatches={m8}) | W4A4={c4}/{N_TEST} (mismatches={m4})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
