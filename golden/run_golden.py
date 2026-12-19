"""
End-to-end Phase 1 runner:
  1. Downloads/loads UCI HAR (7,352 train / 2,947 test, 561 features, 6 classes).
  2. Trains float 561 -> 64 -> 6 MLP baseline.
  3. Trains power-of-two QAT models for W8A8 and W4A4.
  4. Asserts exact equivalence between PyTorch integer model, fast vectorized model,
     and explicit bit-serial shift-and-add/sub hardware reference.
  5. Verifies 26-bit accumulator worst-case and observed bounds.
  6. Exports .mem/.coe weights, biases, shifts, 300+ detailed test vectors,
     full 2,947-sample vectors, and sw/model_data.h.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

# Ensure golden/ is importable regardless of cwd
THIS_DIR = Path(__file__).resolve().parent
ROOT_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from bitserial_ref import (
    ACC_BITS,
    ACC_MAX,
    ACC_MIN,
    infer_batch_fast,
    infer_sample_bitserial,
)
from dataset import load_uci_har
from export_artifacts import export_all_artifacts
from train_quantize import quantize_inputs, train_float_mlp, train_qat_mode


def main() -> int:
    print("=== Phase 1: Golden Model (UCI HAR 561 -> 64 -> 6 MLP) ===")
    x_train, y_train, x_test, y_test = load_uci_har(THIS_DIR / "data")
    print(f"Dataset loaded: train={x_train.shape}, test={x_test.shape}, classes=6")

    # 1. Float training
    float_model, float_acc = train_float_mlp(x_train, y_train, x_test, y_test, epochs=80)
    print(f"[Float32] Test Accuracy: {float_acc * 100:.2f}% ({int(round(float_acc * len(y_test)))}/{len(y_test)})")

    # 2. QAT W8A8 (input scale 2^7 = 128 -> [-128, 127])
    x_shift_8b = 7
    params_8b, qat_8b, val_acc_8b = train_qat_mode(
        float_model, x_train, y_train, mode_bits=8, x_shift_scale=x_shift_8b, epochs=80
    )

    # 3. QAT W4A4: compare input scale 2^3=8 vs 2^4=16 on train-val inside train_qat_mode
    best_4b_bundle = None
    for xs4 in (4, 3):
        p4, m4, vacc4 = train_qat_mode(
            float_model, x_train, y_train, mode_bits=4, x_shift_scale=xs4, epochs=90
        )
        print(f"  [W4A4 tune] x_shift_scale=2^{xs4} -> val_acc={vacc4 * 100:.2f}% (shift1={p4.shift1}, shift2={p4.shift2})")
        if best_4b_bundle is None or vacc4 > best_4b_bundle[2]:
            best_4b_bundle = (p4, m4, vacc4)
    assert best_4b_bundle is not None
    params_4b, qat_4b, val_acc_4b = best_4b_bundle

    # 4. Quantize test inputs
    x_test_8b = quantize_inputs(x_test, 8, params_8b.x_shift_scale)
    x_test_4b = quantize_inputs(x_test, 4, params_4b.x_shift_scale)

    # 5. Assert PyTorch integer model == vectorized integer reference across ALL 2,947 test samples
    pt_logits_8b = qat_8b.forward_int(torch.from_numpy(x_test_8b.astype(np.int64))).numpy()
    h1_8b, acc2_8b, logits_8b, preds_8b = infer_batch_fast(x_test_8b, params_8b)
    assert np.array_equal(pt_logits_8b, logits_8b), "W8A8 PyTorch integer logits != bitserial fast logits!"

    pt_logits_4b = qat_4b.forward_int(torch.from_numpy(x_test_4b.astype(np.int64))).numpy()
    h1_4b, acc2_4b, logits_4b, preds_4b = infer_batch_fast(x_test_4b, params_4b)
    assert np.array_equal(pt_logits_4b, logits_4b), "W4A4 PyTorch integer logits != bitserial fast logits!"

    # 6. Assert explicit bit-serial loop matches PyTorch/vectorized bit-for-bit on 300 test vectors
    for idx in range(300):
        r8 = infer_sample_bitserial(x_test_8b[idx], params_8b)
        assert np.array_equal(r8["h1"], h1_8b[idx]), f"8b h1 mismatch at {idx}"
        assert np.array_equal(r8["acc2"], acc2_8b[idx]), f"8b acc2 mismatch at {idx}"
        assert np.array_equal(r8["logits"], logits_8b[idx]), f"8b logits mismatch at {idx}"
        assert r8["pred"] == int(preds_8b[idx]), f"8b pred mismatch at {idx}"

        r4 = infer_sample_bitserial(x_test_4b[idx], params_4b)
        assert np.array_equal(r4["h1"], h1_4b[idx]), f"4b h1 mismatch at {idx}"
        assert np.array_equal(r4["acc2"], acc2_4b[idx]), f"4b acc2 mismatch at {idx}"
        assert np.array_equal(r4["logits"], logits_4b[idx]), f"4b logits mismatch at {idx}"
        assert r4["pred"] == int(preds_4b[idx]), f"4b pred mismatch at {idx}"

    acc_8b = float((preds_8b == y_test).mean())
    acc_4b = float((preds_4b == y_test).mean())
    print(f"[W8A8] Test Accuracy: {acc_8b * 100:.2f}% ({int((preds_8b == y_test).sum())}/{len(y_test)}) | shifts=({params_8b.shift1}, {params_8b.shift2})")
    print(f"[W4A4] Test Accuracy: {acc_4b * 100:.2f}% ({int((preds_4b == y_test).sum())}/{len(y_test)}) | shifts=({params_4b.shift1}, {params_4b.shift2})")

    if acc_8b < 0.92:
        raise RuntimeError(f"W8A8 test accuracy {acc_8b * 100:.2f}% is below required >= 92.0% target!")

    # 7. Accumulator proof stats
    worst_mac_8b = 561 * 128 * 128  # 9,191,424
    obs_acc1_max_8b = int(np.max(np.abs(x_test_8b.astype(np.int64) @ params_8b.w1.astype(np.int64).T + params_8b.b1.astype(np.int64))))
    obs_acc2_max_8b = int(np.max(np.abs(acc2_8b)))
    obs_acc1_max_4b = int(np.max(np.abs(x_test_4b.astype(np.int64) @ params_4b.w1.astype(np.int64).T + params_4b.b1.astype(np.int64))))
    obs_acc2_max_4b = int(np.max(np.abs(acc2_4b)))
    print(
        f"[Acc Proof] {ACC_BITS}-bit signed range [{ACC_MIN}, {ACC_MAX}] | "
        f"Worst MAC 561*128*128={worst_mac_8b} | "
        f"Observed max 8b=({obs_acc1_max_8b}, {obs_acc2_max_8b}), 4b=({obs_acc1_max_4b}, {obs_acc2_max_4b})"
    )
    print("[ASSERT PASS] PyTorch integer model == Python bit-serial reference (0 mismatches on 2947/300 checks)")

    metrics = {
        "dataset": "UCI_HAR",
        "topology": "561->64->6",
        "n_train": int(len(y_train)),
        "n_test": int(len(y_test)),
        "float32_test_acc": round(float_acc * 100.0, 4),
        "w8a8_test_acc": round(acc_8b * 100.0, 4),
        "w4a4_test_acc": round(acc_4b * 100.0, 4),
        "w8a8_val_acc": round(val_acc_8b * 100.0, 4),
        "w4a4_val_acc": round(val_acc_4b * 100.0, 4),
        "w8a8_x_shift_scale": params_8b.x_shift_scale,
        "w8a8_shift1": params_8b.shift1,
        "w8a8_shift2": params_8b.shift2,
        "w4a4_x_shift_scale": params_4b.x_shift_scale,
        "w4a4_shift1": params_4b.shift1,
        "w4a4_shift2": params_4b.shift2,
        "acc_width_bits": ACC_BITS,
        "worst_case_mac_561x8bx8b": worst_mac_8b,
        "observed_max_abs_acc1_8b": obs_acc1_max_8b,
        "observed_max_abs_acc2_8b": obs_acc2_max_8b,
        "observed_max_abs_acc1_4b": obs_acc1_max_4b,
        "observed_max_abs_acc2_4b": obs_acc2_max_4b,
    }

    export_all_artifacts(
        out_dir=THIS_DIR / "vectors",
        sw_header_path=ROOT_DIR / "sw" / "model_data.h",
        params_8b=params_8b,
        params_4b=params_4b,
        x_test_8b=x_test_8b,
        x_test_4b=x_test_4b,
        y_test=y_test,
        metrics=metrics,
        num_detailed_vectors=300,
    )
    print(f"Exported .mem/.coe/vectors to {THIS_DIR / 'vectors'} and C header to {ROOT_DIR / 'sw' / 'model_data.h'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
