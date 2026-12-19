"""
Hardware-exact MAC-free bit-serial integer golden reference.

Mirrors the PL hardware pipeline bit-for-bit:
  1. Bit-serial linear layer:
       For each input i in 0..N_in-1:
         For each bit-plane b in 0..B-1 (LSB first):
           term = (w_ji << b) if x_i[b] == 1 else 0
           if is_signed_in and b == B - 1:
             acc_j -= term
           else:
             acc_j += term
  2. Bias add (26-bit signed accumulator, proved overflow-free)
  3. Optional ReLU (for FC1 hidden layer; skipped for FC2 logits)
  4. Arithmetic right shift by per-layer, per-mode shift (>> shift)
  5. Saturation to target activation width
  6. Deterministic hardware ArgMax (lowest index wins on exact tie)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

import numpy as np

ACC_BITS = 26
ACC_MIN = -(1 << (ACC_BITS - 1))  # -33,554,432
ACC_MAX = (1 << (ACC_BITS - 1)) - 1  # +33,554,431


def check_acc_bounds(vals: np.ndarray, name: str = "acc") -> None:
    vmin = int(np.min(vals))
    vmax = int(np.max(vals))
    if vmin < ACC_MIN or vmax > ACC_MAX:
        raise OverflowError(
            f"{name} exceeded {ACC_BITS}-bit signed range [{ACC_MIN}, {ACC_MAX}]: "
            f"observed [{vmin}, {vmax}]"
        )


def bit_serial_linear_exact(
    x_vec: np.ndarray,
    weights: np.ndarray,
    bias: np.ndarray,
    n_bits: int,
    is_signed_in: bool,
) -> np.ndarray:
    """
    Exact bit-serial shift-and-add/sub implementation matching the Verilog PE array.
    x_vec: shape (N_in,), integer values
    weights: shape (N_out, N_in), signed integer values
    bias: shape (N_out,), signed integer values
    Returns int64 accumulator vector after bias add, shape (N_out,).
    """
    n_out, n_in = weights.shape
    assert x_vec.shape == (n_in,)
    assert bias.shape == (n_out,)

    x_int = x_vec.astype(np.int64)
    w_int = weights.astype(np.int64)
    acc = np.zeros((n_out,), dtype=np.int64)

    mask = (1 << n_bits) - 1
    x_u = x_int & mask

    for i in range(n_in):
        xi_bits = int(x_u[i])
        wi_col = w_int[:, i]
        for b in range(n_bits):
            if (xi_bits >> b) & 1:
                term = wi_col << b
                if is_signed_in and (b == n_bits - 1):
                    acc -= term
                else:
                    acc += term
        check_acc_bounds(acc, "partial_acc")

    acc_with_bias = acc + bias.astype(np.int64)
    check_acc_bounds(acc_with_bias, "acc_with_bias")
    return acc_with_bias


def post_process_layer(
    acc_with_bias: np.ndarray,
    shift: int,
    apply_relu: bool,
    sat_min: int,
    sat_max: int,
) -> np.ndarray:
    """
    Hardware post-processing: ReLU -> arithmetic right shift -> saturate.
    Uses Python >> which is exact arithmetic right shift (floor division by 2**shift),
    matching Verilog $signed(val) >>> shift bit-for-bit.
    """
    val = acc_with_bias.astype(np.int64)
    if apply_relu:
        val = np.maximum(val, 0)
    if shift > 0:
        val = val >> shift
    val = np.clip(val, sat_min, sat_max)
    return val


def hw_argmax(logits: np.ndarray) -> int:
    """Deterministic ArgMax matching hardware sequential scan (strict >)."""
    best_idx = 0
    best_val = int(logits[0])
    for c in range(1, len(logits)):
        v = int(logits[c])
        if v > best_val:
            best_val = v
            best_idx = c
    return best_idx


@dataclass
class QuantizedMLPParams:
    mode_bits: int  # 8 or 4
    w1: np.ndarray  # (64, 561) int8
    b1: np.ndarray  # (64,) int32
    shift1: int
    w2: np.ndarray  # (6, 64) int8
    b2: np.ndarray  # (6,) int32
    shift2: int
    x_shift_scale: int  # power-of-two exponent k such that x_q = clip(round(x * 2**k), x_min, x_max)

    @property
    def x_min(self) -> int:
        return -(1 << (self.mode_bits - 1))

    @property
    def x_max(self) -> int:
        return (1 << (self.mode_bits - 1)) - 1

    @property
    def h_max(self) -> int:
        return (1 << self.mode_bits) - 1  # unsigned post-ReLU: 255 or 15

    @property
    def out_min(self) -> int:
        return -(1 << (self.mode_bits - 1))

    @property
    def out_max(self) -> int:
        return (1 << (self.mode_bits - 1)) - 1


def infer_sample_bitserial(
    x_q: np.ndarray, params: QuantizedMLPParams
) -> Dict[str, np.ndarray | int]:
    """Run exact bit-serial single-sample inference with all intermediate taps."""
    acc1 = bit_serial_linear_exact(
        x_q, params.w1, params.b1, n_bits=params.mode_bits, is_signed_in=True
    )
    h1 = post_process_layer(
        acc1, shift=params.shift1, apply_relu=True, sat_min=0, sat_max=params.h_max
    )
    acc2 = bit_serial_linear_exact(
        h1, params.w2, params.b2, n_bits=params.mode_bits, is_signed_in=False
    )
    logits = post_process_layer(
        acc2,
        shift=params.shift2,
        apply_relu=False,
        sat_min=params.out_min,
        sat_max=params.out_max,
    )
    pred = hw_argmax(logits)
    return {
        "acc1": acc1,
        "h1": h1,
        "acc2": acc2,
        "logits": logits,
        "pred": pred,
    }


def infer_batch_fast(
    x_q_batch: np.ndarray, params: QuantizedMLPParams
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Fast vectorized integer execution mathematically equivalent to bit-serial PE array.
    Verified bit-exact against infer_sample_bitserial on test subsets.
    """
    x = x_q_batch.astype(np.int64)
    w1 = params.w1.astype(np.int64)
    b1 = params.b1.astype(np.int64)
    acc1 = x @ w1.T + b1
    check_acc_bounds(acc1, "batch_acc1")

    h1 = np.maximum(acc1, 0)
    if params.shift1 > 0:
        h1 = h1 >> params.shift1
    h1 = np.clip(h1, 0, params.h_max)

    w2 = params.w2.astype(np.int64)
    b2 = params.b2.astype(np.int64)
    acc2 = h1 @ w2.T + b2
    check_acc_bounds(acc2, "batch_acc2")

    logits = acc2 if params.shift2 == 0 else (acc2 >> params.shift2)
    logits = np.clip(logits, params.out_min, params.out_max)

    # Strict > argmax (np.argmax already returns the first index on ties)
    preds = np.argmax(logits, axis=1)
    return h1, acc2, logits, preds
