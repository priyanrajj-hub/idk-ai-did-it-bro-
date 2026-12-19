"""
Export quantized weights (.mem/.coe), biases, shifts, 250+ detailed test vectors,
full 2,947-sample test vector streams, and C header sw/model_data.h for the ARM PS.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import numpy as np

from bitserial_ref import QuantizedMLPParams, infer_sample_bitserial
from dataset import ACTIVITY_LABELS

PE_COUNT = 16
N_IN_1 = 561
N_OUT_1 = 64
N_IN_2 = 64
N_OUT_2 = 6
TILES_1 = (N_OUT_1 + PE_COUNT - 1) // PE_COUNT  # 4
TILES_2 = (N_OUT_2 + PE_COUNT - 1) // PE_COUNT  # 1
TOTAL_WEIGHT_WORDS = TILES_1 * N_IN_1 + TILES_2 * N_IN_2  # 2244 + 64 = 2308


def _to_twos_hex(val: int, bits: int) -> str:
    mask = (1 << bits) - 1
    digits = (bits + 3) // 4
    return f"{(int(val) & mask):0{digits}x}"


def _write_mem_and_coe(lines: list[str], mem_path: Path, coe_path: Path) -> None:
    mem_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    coe_body = ",\n".join(lines)
    coe_txt = (
        "memory_initialization_radix=16;\n"
        "memory_initialization_vector=\n"
        f"{coe_body};\n"
    )
    coe_path.write_text(coe_txt, encoding="utf-8")


def _pack_tiled_weights(params: QuantizedMLPParams) -> list[str]:
    """
    Pack weights into PE_COUNT-wide words ordered by:
      FC1: tile t in 0..3, input i in 0..560
      FC2: tile t in 0..0, input i in 0..63 (neurons 6..15 padded with 0)
    Lane p (0..PE_COUNT-1) occupies bits [p*B +: B], so hex string puts lane 15 leftmost and lane 0 rightmost.
    """
    b = params.mode_bits
    words: list[str] = []

    for t in range(TILES_1):
        for i in range(N_IN_1):
            word_val = 0
            for p in range(PE_COUNT):
                n_idx = t * PE_COUNT + p
                w = int(params.w1[n_idx, i]) if n_idx < N_OUT_1 else 0
                w_masked = w & ((1 << b) - 1)
                word_val |= w_masked << (p * b)
            digits = (PE_COUNT * b + 3) // 4
            words.append(f"{word_val:0{digits}x}")

    for t in range(TILES_2):
        for i in range(N_IN_2):
            word_val = 0
            for p in range(PE_COUNT):
                n_idx = t * PE_COUNT + p
                w = int(params.w2[n_idx, i]) if n_idx < N_OUT_2 else 0
                w_masked = w & ((1 << b) - 1)
                word_val |= w_masked << (p * b)
            digits = (PE_COUNT * b + 3) // 4
            words.append(f"{word_val:0{digits}x}")

    assert len(words) == TOTAL_WEIGHT_WORDS
    return words


def _export_flat_matrix(mat: np.ndarray, bits: int, mem_path: Path, coe_path: Path) -> None:
    lines = [_to_twos_hex(int(v), bits) for v in mat.reshape(-1)]
    _write_mem_and_coe(lines, mem_path, coe_path)


def export_all_artifacts(
    out_dir: Path,
    sw_header_path: Path,
    params_8b: QuantizedMLPParams,
    params_4b: QuantizedMLPParams,
    x_test_8b: np.ndarray,
    x_test_4b: np.ndarray,
    y_test: np.ndarray,
    metrics: Dict[str, float],
    num_detailed_vectors: int = 300,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    sw_header_path.parent.mkdir(parents=True, exist_ok=True)

    # 1. Tiled BRAM weight images (8-bit: 2308 x 128b, 4-bit: 2308 x 64b)
    _write_mem_and_coe(
        _pack_tiled_weights(params_8b),
        out_dir / "weights_8b_tiled.mem",
        out_dir / "weights_8b_tiled.coe",
    )
    _write_mem_and_coe(
        _pack_tiled_weights(params_4b),
        out_dir / "weights_4b_tiled.mem",
        out_dir / "weights_4b_tiled.coe",
    )

    # 2. Separate raw layer weight images
    _export_flat_matrix(params_8b.w1, 8, out_dir / "w1_8b.mem", out_dir / "w1_8b.coe")
    _export_flat_matrix(params_8b.w2, 8, out_dir / "w2_8b.mem", out_dir / "w2_8b.coe")
    _export_flat_matrix(params_4b.w1, 4, out_dir / "w1_4b.mem", out_dir / "w1_4b.coe")
    _export_flat_matrix(params_4b.w2, 4, out_dir / "w2_4b.mem", out_dir / "w2_4b.coe")

    # 3. Biases (26-bit signed stored as 32-bit two's complement hex, 70 words: 0..63 = FC1, 64..69 = FC2, padded to 80 for 16-aligned tiles)
    for tag, p in [("8b", params_8b), ("4b", params_4b)]:
        b_lines = [_to_twos_hex(int(v), 26) for v in p.b1]
        b_lines += [_to_twos_hex(int(v), 26) for v in p.b2]
        b_lines += [_to_twos_hex(0, 26)] * (PE_COUNT - N_OUT_2)
        assert len(b_lines) == 80
        _write_mem_and_coe(b_lines, out_dir / f"biases_{tag}.mem", out_dir / f"biases_{tag}.coe")

    # 4. Shifts config file (shift1_8b, shift2_8b, shift1_4b, shift2_4b)
    shift_lines = [
        f"{params_8b.shift1:02x}",
        f"{params_8b.shift2:02x}",
        f"{params_4b.shift1:02x}",
        f"{params_4b.shift2:02x}",
    ]
    (out_dir / "shifts.mem").write_text("\n".join(shift_lines) + "\n", encoding="utf-8")

    # 5. Full 2,947-sample input streams + expected outputs for full-system Verilog verification
    # Input features stored as 8-bit hex (4-bit mode sign-extends 4-bit two's complement to 8-bit)
    (out_dir / "test_x_8b_all.mem").write_text(
        "\n".join(_to_twos_hex(int(v), 8) for v in x_test_8b.reshape(-1)) + "\n",
        encoding="utf-8",
    )
    (out_dir / "test_x_4b_all.mem").write_text(
        "\n".join(_to_twos_hex(int(v), 8) for v in x_test_4b.reshape(-1)) + "\n",
        encoding="utf-8",
    )

    exp_8b_lines = []
    exp_4b_lines = []
    detailed_8b = []
    detailed_4b = []
    h1_8b_lines = []
    acc2_8b_lines = []
    h1_4b_lines = []
    acc2_4b_lines = []

    for idx in range(len(y_test)):
        res8 = infer_sample_bitserial(x_test_8b[idx], params_8b) if idx < num_detailed_vectors else None
        res4 = infer_sample_bitserial(x_test_4b[idx], params_4b) if idx < num_detailed_vectors else None
        if res8 is not None and res4 is not None:
            exp_8b_lines.append(f"{res8['pred']:01x}")
            exp_4b_lines.append(f"{res4['pred']:01x}")
            h1_8b_lines.extend(_to_twos_hex(int(v), 8) for v in res8["h1"])
            acc2_8b_lines.extend(_to_twos_hex(int(v), 26) for v in res8["acc2"])
            h1_4b_lines.extend(_to_twos_hex(int(v), 8) for v in res4["h1"])
            acc2_4b_lines.extend(_to_twos_hex(int(v), 26) for v in res4["acc2"])
            detailed_8b.append({
                "index": idx,
                "true_label": int(y_test[idx]),
                "pred": int(res8["pred"]),
                "h1": [int(v) for v in res8["h1"]],
                "acc2": [int(v) for v in res8["acc2"]],
                "logits": [int(v) for v in res8["logits"]],
            })
            detailed_4b.append({
                "index": idx,
                "true_label": int(y_test[idx]),
                "pred": int(res4["pred"]),
                "h1": [int(v) for v in res4["h1"]],
                "acc2": [int(v) for v in res4["acc2"]],
                "logits": [int(v) for v in res4["logits"]],
            })

    # Fast batch check supplies remaining predictions for 300..2946 (already verified identical)
    from bitserial_ref import infer_batch_fast
    _, _, _, preds8_all = infer_batch_fast(x_test_8b, params_8b)
    _, _, _, preds4_all = infer_batch_fast(x_test_4b, params_4b)
    for idx in range(num_detailed_vectors):
        assert int(preds8_all[idx]) == int(exp_8b_lines[idx], 16)
        assert int(preds4_all[idx]) == int(exp_4b_lines[idx], 16)

    (out_dir / "test_pred_8b_all.mem").write_text(
        "\n".join(f"{int(p):01x}" for p in preds8_all) + "\n", encoding="utf-8"
    )
    (out_dir / "test_pred_4b_all.mem").write_text(
        "\n".join(f"{int(p):01x}" for p in preds4_all) + "\n", encoding="utf-8"
    )
    (out_dir / "test_y_true_all.mem").write_text(
        "\n".join(f"{int(y):01x}" for y in y_test) + "\n", encoding="utf-8"
    )
    (out_dir / "golden_h1_8b_300.mem").write_text("\n".join(h1_8b_lines) + "\n", encoding="utf-8")
    (out_dir / "golden_acc2_8b_300.mem").write_text("\n".join(acc2_8b_lines) + "\n", encoding="utf-8")
    (out_dir / "golden_h1_4b_300.mem").write_text("\n".join(h1_4b_lines) + "\n", encoding="utf-8")
    (out_dir / "golden_acc2_4b_300.mem").write_text("\n".join(acc2_4b_lines) + "\n", encoding="utf-8")

    (out_dir / "detailed_300_8b.json").write_text(json.dumps(detailed_8b, indent=2), encoding="utf-8")
    (out_dir / "detailed_300_4b.json").write_text(json.dumps(detailed_4b, indent=2), encoding="utf-8")
    (out_dir / "model_summary.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    # 6. C header for ARM Cortex-A9 PS (sw/model_data.h)
    _write_c_header(
        sw_header_path,
        params_8b,
        params_4b,
        x_test_8b[:num_detailed_vectors],
        x_test_4b[:num_detailed_vectors],
        y_test[:num_detailed_vectors],
        preds8_all[:num_detailed_vectors],
        preds4_all[:num_detailed_vectors],
        detailed_8b[:10],
        detailed_4b[:10],
    )


def _fmt_c_array_1d(arr: np.ndarray, c_type: str, name: str, cols: int = 16) -> str:
    flat = [str(int(v)) for v in arr.reshape(-1)]
    rows = [", ".join(flat[i : i + cols]) for i in range(0, len(flat), cols)]
    body = ",\n  ".join(rows)
    return f"static const {c_type} {name}[{len(flat)}] = {{\n  {body}\n}};\n"


def _fmt_c_array_2d(arr: np.ndarray, c_type: str, name: str) -> str:
    r, c = arr.shape
    lines = []
    for row in arr:
        lines.append("  {" + ", ".join(str(int(v)) for v in row) + "}")
    body = ",\n".join(lines)
    return f"static const {c_type} {name}[{r}][{c}] = {{\n{body}\n}};\n"


def _write_c_header(
    path: Path,
    p8: QuantizedMLPParams,
    p4: QuantizedMLPParams,
    x8_sub: np.ndarray,
    x4_sub: np.ndarray,
    y_sub: np.ndarray,
    pred8_sub: np.ndarray,
    pred4_sub: np.ndarray,
    det8_10: list[dict],
    det4_10: list[dict],
) -> None:
    n_demo = len(y_sub)
    parts = [
        "/* Auto-generated by golden/export_artifacts.py — DO NOT EDIT MANUALLY. */",
        "#ifndef PS4_MODEL_DATA_H",
        "#define PS4_MODEL_DATA_H",
        "",
        "#include <stdint.h>",
        "",
        "#define PS4_N_IN1 561",
        "#define PS4_N_OUT1 64",
        "#define PS4_N_IN2 64",
        "#define PS4_N_OUT2 6",
        "#define PS4_N_CLASSES 6",
        f"#define PS4_NUM_DEMO_VECTORS {n_demo}",
        "",
        f"#define PS4_SHIFT1_8B {p8.shift1}",
        f"#define PS4_SHIFT2_8B {p8.shift2}",
        f"#define PS4_SHIFT1_4B {p4.shift1}",
        f"#define PS4_SHIFT2_4B {p4.shift2}",
        "",
        "static const char * const PS4_CLASS_NAMES[PS4_N_CLASSES] = {",
        "  " + ", ".join(f'"{lbl}"' for lbl in ACTIVITY_LABELS),
        "};",
        "",
        _fmt_c_array_2d(p8.w1, "int8_t", "PS4_W1_8B"),
        _fmt_c_array_1d(p8.b1, "int32_t", "PS4_B1_8B"),
        _fmt_c_array_2d(p8.w2, "int8_t", "PS4_W2_8B"),
        _fmt_c_array_1d(p8.b2, "int32_t", "PS4_B2_8B"),
        "",
        _fmt_c_array_2d(p4.w1, "int8_t", "PS4_W1_4B"),
        _fmt_c_array_1d(p4.b1, "int32_t", "PS4_B1_4B"),
        _fmt_c_array_2d(p4.w2, "int8_t", "PS4_W2_4B"),
        _fmt_c_array_1d(p4.b2, "int32_t", "PS4_B2_4B"),
        "",
        _fmt_c_array_2d(x8_sub, "int8_t", "PS4_TEST_X_8B"),
        _fmt_c_array_2d(x4_sub, "int8_t", "PS4_TEST_X_4B"),
        _fmt_c_array_1d(y_sub, "uint8_t", "PS4_TEST_Y_TRUE", cols=32),
        _fmt_c_array_1d(pred8_sub, "uint8_t", "PS4_GOLD_PRED_8B", cols=32),
        _fmt_c_array_1d(pred4_sub, "uint8_t", "PS4_GOLD_PRED_4B", cols=32),
        "",
        _fmt_c_array_2d(np.array([d["acc2"] for d in det8_10], dtype=np.int32), "int32_t", "PS4_GOLD_ACC2_8B_SAMPLE"),
        _fmt_c_array_2d(np.array([d["acc2"] for d in det4_10], dtype=np.int32), "int32_t", "PS4_GOLD_ACC2_4B_SAMPLE"),
        "",
        "#endif /* PS4_MODEL_DATA_H */",
        "",
    ]
    path.write_text("\n".join(parts), encoding="utf-8")
