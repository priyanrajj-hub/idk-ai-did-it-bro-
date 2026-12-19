"""
Pytest verification suite for Phase 1 / Review 1 golden model deliverables:
  - Threshold checks: W8A8 >= 90%, W4A4 reported cleanly, 26b accumulator bounds safe
  - Bit-exact verification: pure-integer bit-serial reference vs. np.int64 matmul
  - Export verification: .mem/.coe, tb/vectors/{mode8,mode4,README.md}, sw/model_data.h
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pytest

from bitserial_ref import (
    ACC_MAX,
    ACC_MIN,
    QuantizedMLPParams,
    hw_argmax,
    infer_sample_bitserial,
)

ROOT = Path(__file__).resolve().parent.parent
GVEC = ROOT / "golden" / "vectors"
TVEC = ROOT / "tb" / "vectors"


def _parse_signed_hex(hex_str: str, bits: int) -> int:
    v = int(hex_str, 16)
    sign_bit = 1 << (bits - 1)
    return v - (1 << bits) if (v & sign_bit) else v


def _load_params(mode_bits: int) -> QuantizedMLPParams:
    mdir = TVEC / ("mode8" if mode_bits == 8 else "mode4")
    w1_vals = [_parse_signed_hex(s, mode_bits) for s in (mdir / "w1.mem").read_text().splitlines() if s.strip()]
    w2_vals = [_parse_signed_hex(s, mode_bits) for s in (mdir / "w2.mem").read_text().splitlines() if s.strip()]
    b_vals = [_parse_signed_hex(s, 26) for s in (mdir / "biases.mem").read_text().splitlines() if s.strip()]
    shifts = [int(s, 16) for s in (mdir / "shifts.mem").read_text().splitlines() if s.strip()]
    s1, s2 = (shifts[0], shifts[1]) if mode_bits == 8 else (shifts[2], shifts[3])

    return QuantizedMLPParams(
        mode_bits=mode_bits,
        w1=np.array(w1_vals, dtype=np.int64).reshape(64, 561),
        b1=np.array(b_vals[:64], dtype=np.int64),
        shift1=s1,
        w2=np.array(w2_vals, dtype=np.int64).reshape(6, 64),
        b2=np.array(b_vals[64:70], dtype=np.int64),
        shift2=s2,
        x_shift_scale=7 if mode_bits == 8 else 3,
    )


def _np_int64_matmul_ref(x_q: np.ndarray, p: QuantizedMLPParams) -> tuple[np.ndarray, np.ndarray, int]:
    acc1 = p.w1 @ x_q.astype(np.int64) + p.b1
    h1 = np.clip(np.maximum(acc1, 0) >> p.shift1, 0, p.h_max)
    acc2 = p.w2 @ h1 + p.b2
    logits = np.clip(acc2 >> p.shift2, p.out_min, p.out_max)
    pred = hw_argmax(logits)
    return h1, acc2, pred


def test_results_json_and_thresholds() -> None:
    res = json.loads((ROOT / "golden" / "results.json").read_text(encoding="utf-8"))
    assert res["dataset"] == "UCI_HAR"
    assert res["n_train"] == 7352
    assert res["n_test"] == 2947
    assert res["accuracy_pct"]["w8a8"] >= 90.0
    assert res["accuracy_pct"]["w4a4"] > 80.0
    assert res["accumulator_proof"]["acc_width_bits"] == 26
    assert res["accumulator_proof"]["worst_case_mac_561x8bx8b"] == 561 * 128 * 128
    assert res["accumulator_proof"]["worst_case_mac_561x8bx8b"] <= ACC_MAX
    cm = res["cycle_model"]
    assert cm["measured_rtl_cycles_8b"] == 562 + cm["post_cycles"] + cm["compute_cycles_8b"] == 19106
    assert cm["measured_rtl_cycles_4b"] == 562 + cm["post_cycles"] + cm["compute_cycles_4b"] == 9874


@pytest.mark.parametrize("mode_bits", [8, 4])
def test_bitserial_exact_vs_int64_and_dumps(mode_bits: int) -> None:
    p = _load_params(mode_bits)
    mdir = TVEC / ("mode8" if mode_bits == 8 else "mode4")

    x_raw = [_parse_signed_hex(s, 8) for s in (mdir / "test_x_256.mem").read_text().splitlines() if s.strip()]
    h1_gold = [int(s, 16) for s in (mdir / "test_h1_256.mem").read_text().splitlines() if s.strip()]
    acc2_gold = [_parse_signed_hex(s, 26) for s in (mdir / "test_acc2_256.mem").read_text().splitlines() if s.strip()]
    pred_gold = [int(s, 16) for s in (mdir / "test_pred_256.mem").read_text().splitlines() if s.strip()]

    assert len(x_raw) == 256 * 561
    assert len(h1_gold) == 256 * 64
    assert len(acc2_gold) == 256 * 6
    assert len(pred_gold) == 256

    x_mat = np.array(x_raw, dtype=np.int64).reshape(256, 561)
    h1_mat = np.array(h1_gold, dtype=np.int64).reshape(256, 64)
    acc2_mat = np.array(acc2_gold, dtype=np.int64).reshape(256, 6)

    # Verify first 64 samples fully with bit-serial loop + all 256 against np.int64 reference
    for idx in range(64):
        tap = infer_sample_bitserial(x_mat[idx], p)
        h1_m, acc2_m, pred_m = _np_int64_matmul_ref(x_mat[idx], p)
        assert np.array_equal(tap["h1"], h1_m)
        assert np.array_equal(tap["acc2"], acc2_m)
        assert tap["pred"] == pred_m
        assert np.array_equal(tap["h1"], h1_mat[idx])
        assert np.array_equal(tap["acc2"], acc2_mat[idx])
        assert tap["pred"] == pred_gold[idx]

    for idx in range(256):
        h1_m, acc2_m, pred_m = _np_int64_matmul_ref(x_mat[idx], p)
        assert ACC_MIN <= int(np.min(acc2_m)) and int(np.max(acc2_m)) <= ACC_MAX
        assert np.array_equal(h1_m, h1_mat[idx])
        assert np.array_equal(acc2_m, acc2_mat[idx])
        assert pred_m == pred_gold[idx]


def _bitserial_linear_batch_exact(
    x_mat: np.ndarray,
    weights: np.ndarray,
    bias: np.ndarray,
    n_bits: int,
    is_signed_in: bool,
) -> np.ndarray:
    """Exact bit-plane shift-and-add/sub loop over all samples at once (no '*' or '@')."""
    n_samples = x_mat.shape[0]
    n_out, n_in = weights.shape
    mask = (1 << n_bits) - 1
    x_u = x_mat.astype(np.int64) & mask
    w_int = weights.astype(np.int64)
    acc = np.zeros((n_samples, n_out), dtype=np.int64)

    for i in range(n_in):
        xi_bits = x_u[:, i]
        wi_col = w_int[:, i]
        for b in range(n_bits):
            active = ((xi_bits >> b) & 1).astype(bool)
            if np.any(active):
                term = wi_col << b
                if is_signed_in and (b == n_bits - 1):
                    acc[active] -= term
                else:
                    acc[active] += term
        assert ACC_MIN <= int(np.min(acc)) and int(np.max(acc)) <= ACC_MAX

    acc += bias.astype(np.int64)
    assert ACC_MIN <= int(np.min(acc)) and int(np.max(acc)) <= ACC_MAX
    return acc


@pytest.mark.parametrize("mode_bits", [8, 4])
def test_all_2947_vectors_bitserial_exact_vs_int64(mode_bits: int) -> None:
    """Verify ALL 2,947 golden/vectors/ samples match between int64 matmul and bit-serial ref."""
    p = _load_params(mode_bits)
    tag = "8b" if mode_bits == 8 else "4b"
    x_raw = [_parse_signed_hex(s, 8) for s in (GVEC / f"test_x_{tag}_all.mem").read_text().splitlines() if s.strip()]
    pred_gold = np.array(
        [int(s, 16) for s in (GVEC / f"test_pred_{tag}_all.mem").read_text().splitlines() if s.strip()],
        dtype=np.int64,
    )

    assert len(x_raw) == 2947 * 561
    assert len(pred_gold) == 2947
    x_mat = np.array(x_raw, dtype=np.int64).reshape(2947, 561)

    # Plain int64 matrix-multiply reference for all 2,947 samples
    acc1_mm = x_mat @ p.w1.T + p.b1
    h1_mm = np.clip(np.maximum(acc1_mm, 0) >> p.shift1, 0, p.h_max)
    acc2_mm = h1_mm @ p.w2.T + p.b2
    logits_mm = np.clip(acc2_mm >> p.shift2, p.out_min, p.out_max)
    preds_mm = np.argmax(logits_mm, axis=1)

    # Exact bit-plane shift-and-add/sub reference for all 2,947 samples
    acc1_bs = _bitserial_linear_batch_exact(x_mat, p.w1, p.b1, n_bits=mode_bits, is_signed_in=True)
    h1_bs = np.clip(np.maximum(acc1_bs, 0) >> p.shift1, 0, p.h_max)
    acc2_bs = _bitserial_linear_batch_exact(h1_bs, p.w2, p.b2, n_bits=mode_bits, is_signed_in=False)
    logits_bs = np.clip(acc2_bs >> p.shift2, p.out_min, p.out_max)
    preds_bs = np.argmax(logits_bs, axis=1)

    assert np.array_equal(acc1_bs, acc1_mm)
    assert np.array_equal(h1_bs, h1_mm)
    assert np.array_equal(acc2_bs, acc2_mm)
    assert np.array_equal(logits_bs, logits_mm)
    assert np.array_equal(preds_bs, preds_mm)
    assert np.array_equal(preds_bs, pred_gold)

    # Also cross-check scalar infer_sample_bitserial across the tail and evenly spaced indices
    for idx in (0, 255, 512, 1024, 1500, 2048, 2500, 2946):
        tap = infer_sample_bitserial(x_mat[idx], p)
        assert np.array_equal(tap["h1"], h1_bs[idx])
        assert np.array_equal(tap["acc2"], acc2_bs[idx])
        assert tap["pred"] == int(pred_gold[idx])


def test_required_artifacts_present() -> None:
    assert (TVEC / "README.md").is_file()
    assert (ROOT / "sw" / "model_data.h").is_file()
    for m in ("mode8", "mode4"):
        for fn in ("w1.mem", "w1.coe", "w2.mem", "w2.coe", "weights_tiled.mem", "weights_tiled.coe", "biases.mem", "biases.coe", "shifts.mem"):
            assert (TVEC / m / fn).is_file(), f"Missing {m}/{fn}"
