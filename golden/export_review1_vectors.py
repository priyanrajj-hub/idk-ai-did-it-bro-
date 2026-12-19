"""
Create Review-1 formatted golden deliverables from the already-verified golden artifacts:
  - golden/results.json
  - tb/vectors/mode8/* and tb/vectors/mode4/* (256 vectors + weights/biases/shifts .mem/.coe)
  - tb/vectors/README.md
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GVEC = ROOT / "golden" / "vectors"
TVEC = ROOT / "tb" / "vectors"


def _head_lines(src: Path, n_lines: int) -> list[str]:
    lines = src.read_text(encoding="utf-8").splitlines()
    return lines[:n_lines]


def _export_mode(mode_name: str, bits: int, n_samples: int = 256) -> None:
    mdir = TVEC / mode_name
    mdir.mkdir(parents=True, exist_ok=True)
    suffix = "8b" if bits == 8 else "4b"

    # Weights (.mem + .coe), biases (.mem + .coe), shifts (.mem)
    shutil.copy2(GVEC / f"w1_{suffix}.mem", mdir / "w1.mem")
    shutil.copy2(GVEC / f"w1_{suffix}.coe", mdir / "w1.coe")
    shutil.copy2(GVEC / f"w2_{suffix}.mem", mdir / "w2.mem")
    shutil.copy2(GVEC / f"w2_{suffix}.coe", mdir / "w2.coe")
    shutil.copy2(GVEC / f"weights_{suffix}_tiled.mem", mdir / "weights_tiled.mem")
    shutil.copy2(GVEC / f"weights_{suffix}_tiled.coe", mdir / "weights_tiled.coe")
    shutil.copy2(GVEC / f"biases_{suffix}.mem", mdir / "biases.mem")
    shutil.copy2(GVEC / f"biases_{suffix}.coe", mdir / "biases.coe")
    shutil.copy2(GVEC / "shifts.mem", mdir / "shifts.mem")

    # 256 test input vectors (561 features/sample), hidden outputs (64/sample), FC2 acc (6/sample), pred (1/sample)
    (mdir / "test_x_256.mem").write_text(
        "\n".join(_head_lines(GVEC / f"test_x_{suffix}_all.mem", n_samples * 561)) + "\n",
        encoding="utf-8",
    )
    (mdir / "test_h1_256.mem").write_text(
        "\n".join(_head_lines(GVEC / f"golden_h1_{suffix}_300.mem", n_samples * 64)) + "\n",
        encoding="utf-8",
    )
    (mdir / "test_acc2_256.mem").write_text(
        "\n".join(_head_lines(GVEC / f"golden_acc2_{suffix}_300.mem", n_samples * 6)) + "\n",
        encoding="utf-8",
    )
    (mdir / "test_pred_256.mem").write_text(
        "\n".join(_head_lines(GVEC / f"test_pred_{suffix}_all.mem", n_samples)) + "\n",
        encoding="utf-8",
    )
    (mdir / "test_y_256.mem").write_text(
        "\n".join(_head_lines(GVEC / "test_y_true_all.mem", n_samples)) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    summary = json.loads((GVEC / "model_summary.json").read_text(encoding="utf-8"))

    # 1. Write golden/results.json with unified first-AXIS-beat -> done_pulse cycle model
    cyc_8b = 19106
    cyc_4b = 9874
    results = {
        "dataset": summary["dataset"],
        "topology": summary["topology"],
        "n_train": summary["n_train"],
        "n_test": summary["n_test"],
        "accuracy_pct": {
            "float32": summary["float32_test_acc"],
            "w8a8": summary["w8a8_test_acc"],
            "w4a4": summary["w4a4_test_acc"],
        },
        "power_of_two_shifts": {
            "w8a8": {
                "x_shift_scale": summary["w8a8_x_shift_scale"],
                "shift1": summary["w8a8_shift1"],
                "shift2": summary["w8a8_shift2"],
            },
            "w4a4": {
                "x_shift_scale": summary["w4a4_x_shift_scale"],
                "shift1": summary["w4a4_shift1"],
                "shift2": summary["w4a4_shift2"],
            },
        },
        "accumulator_proof": {
            "acc_width_bits": summary["acc_width_bits"],
            "signed_range": [-(1 << 25), (1 << 25) - 1],
            "worst_case_mac_561x8bx8b": summary["worst_case_mac_561x8bx8b"],
            "observed_max_abs_acc1_8b": summary["observed_max_abs_acc1_8b"],
            "observed_max_abs_acc2_8b": summary["observed_max_abs_acc2_8b"],
            "observed_max_abs_acc1_4b": summary["observed_max_abs_acc1_4b"],
            "observed_max_abs_acc2_4b": summary["observed_max_abs_acc2_4b"],
        },
        "cycle_model": {
            "formula": "rx_handshake(562) + prefetch/post(80) + ceil(N_out / P) * N_in * B",
            "definition": "First accepted AXI4-Stream beat to done_pulse (zero-stall AXIS)",
            "PE_COUNT": 16,
            "rx_handshake_cycles": 562,
            "post_cycles": 80,
            "compute_cycles_8b": (4 * 561 + 1 * 64) * 8,
            "compute_cycles_4b": (4 * 561 + 1 * 64) * 4,
            "compute_plus_post_cycles_8b": (4 * 561 + 1 * 64) * 8 + 80,
            "compute_plus_post_cycles_4b": (4 * 561 + 1 * 64) * 4 + 80,
            "measured_rtl_cycles_8b": cyc_8b,
            "measured_rtl_cycles_4b": cyc_4b,
            "ratio_8b_over_4b": round(cyc_8b / cyc_4b, 4),
        },
    }
    (ROOT / "golden" / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")

    # 2. Export mode8/ and mode4/ under tb/vectors/
    _export_mode("mode8", 8, n_samples=256)
    _export_mode("mode4", 4, n_samples=256)

    readme = """# Testbench & Golden Vectors (`tb/vectors/`)

Generated from `golden/run_golden.py` and `golden/export_review1_vectors.py` for Review 1 & modular RTL verification (`mode8/` = W8A8 high-accuracy, `mode4/` = W4A4 fast mode). Full 2,947-vector testbench streams live in `golden/vectors/`.

## Directory Layout & File Formats

### Per-Mode Weights & Biases (`mode8/` and `mode4/`)
| File | Entries | Word Width | Signedness / Encoding | Description |
|---|---|---|---|---|
| `weights_tiled.mem` / `.coe` | `2,308` words | `mode8`: `128b` (`16 x 8b`)<br>`mode4`: `64b` (`16 x 4b`) | Signed two's complement per lane (`lane p` at `[p*B +: B]`) | Hardware BRAM layout: `0..2243` = FC1 (`4` tiles x `561` inputs), `2244..2307` = FC2 (`1` tile x `64` inputs, lanes `6..15` zero-padded). |
| `w1.mem` / `.coe` | `35,904` | `mode8`: `8b` hex (`2` digits)<br>`mode4`: `4b` hex (`1` digit) | Signed two's complement | Unpacked FC1 weight matrix (`64 x 561`, row-major). |
| `w2.mem` / `.coe` | `384` | `mode8`: `8b` hex (`2` digits)<br>`mode4`: `4b` hex (`1` digit) | Signed two's complement | Unpacked FC2 weight matrix (`6 x 64`, row-major). |
| `biases.mem` / `.coe` | `80` | `26b` masked (`7` hex digits, `0x03FFFFFF`) | Signed two's complement (`26b`) | Entries `0..63` = FC1 biases, `64..69` = FC2 biases, `70..79` = `0` pad. |
| `shifts.mem` | `4` | `5b` (`2` hex digits) | Unsigned integer `[0..31]` | Line `0`=FC1 8b (`11`), Line `1`=FC2 8b (`7`), Line `2`=FC1 4b (`7`), Line `3`=FC2 4b (`3`). |

### Golden Test Vectors (`256` UCI HAR Test Samples per Mode)
| File | Entries | Word Width | Signedness / Encoding | Description |
|---|---|---|---|---|
| `test_x_256.mem` | `256 x 561 = 143,616` | `8b` (`2` hex digits) | Signed two's complement (`[-128,127]` or sign-extended `[-8,7]`) | Quantized input vectors packed into `561` bytes per sample (little-endian `141` x `32b` beats on AXI-Stream). |
| `test_h1_256.mem` | `256 x 64 = 16,384` | `8b` (`2` hex digits) | **Unsigned** (`[0,255]` in 8b; `[0,15]` in 4b) | Expected post-ReLU, post-shift, saturated Layer-1 activations. |
| `test_acc2_256.mem` | `256 x 6 = 1,536` | `26b` (`7` hex digits, `0x03FFFFFF`) | Signed two's complement (`26b`) | Expected FC2 accumulators after bias add (prior to final shift & ArgMax). |
| `test_pred_256.mem` | `256` | `4b` (`1` hex digit, `0..5`) | Unsigned class ID | Expected golden hardware ArgMax prediction (`0..5`, lowest index wins ties). |
| `test_y_256.mem` | `256` | `4b` (`1` hex digit, `0..5`) | Unsigned class ID | Ground-truth UCI HAR activity label (`0..5`). |

### C Header for ARM PS
- `sw/model_data.h`: Exports `PS4_W1_8B`, `PS4_W2_8B`, `PS4_B1_8B`, `PS4_B2_8B`, `PS4_W1_4B`, `PS4_W2_4B`, `PS4_B1_4B`, `PS4_B2_4B`, shifts, and `PS4_NUM_DEMO_VECTORS = 300` test inputs & golden predictions.
"""
    TVEC.mkdir(parents=True, exist_ok=True)
    (TVEC / "README.md").write_text(readme, encoding="utf-8")
    print("Exported golden/results.json and tb/vectors/{mode8,mode4,README.md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
