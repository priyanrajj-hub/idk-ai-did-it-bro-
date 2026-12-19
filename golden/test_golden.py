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


def test_required_artifacts_present() -> None:
    assert (TVEC / "README.md").is_file()
    assert (ROOT / "sw" / "model_data.h").is_file()
    for m in ("mode8", "mode4"):
        for fn in ("w1.mem", "w1.coe", "w2.mem", "w2.coe", "weights_tiled.mem", "weights_tiled.coe", "biases.mem", "biases.coe", "shifts.mem"):
            assert (TVEC / m / fn).is_file(), f"Missing {m}/{fn}"
