"""
What is this file?
Step 6 of the Golden Model pipeline: exports quantized weights (.mem and .coe for
4-bit and 8-bit modes), biases, shifts, test vectors, expected hidden/output layers,
and C arrays into golden/vectors/, tb/vectors/, and sw/model_data.h.

How to run:
  python3 golden/06_export_vectors.py [--regen]

Inputs:
  golden/vectors/, tb/vectors/, sw/model_data.h
Outputs:
  Verifies (or regenerates) every required simulation & firmware vector file.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import GVEC_DIR, SW_HEADER_PATH, TVEC_DIR


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--regen", action="store_true", help="Re-run golden/export_artifacts.py")
    args = parser.parse_args()

    if args.regen:
        import runpy
        runpy.run_path(str(Path(__file__).parent / "run_golden.py"), run_name="__main__")

    required = [
        GVEC_DIR / "weights_8b_tiled.mem",
        GVEC_DIR / "weights_4b_tiled.mem",
        GVEC_DIR / "biases_8b.mem",
        GVEC_DIR / "biases_4b.mem",
        GVEC_DIR / "shifts.mem",
        GVEC_DIR / "test_x_8b_all.mem",
        GVEC_DIR / "test_x_4b_all.mem",
        GVEC_DIR / "test_y_true_all.mem",
        GVEC_DIR / "test_pred_8b_all.mem",
        GVEC_DIR / "test_pred_4b_all.mem",
        TVEC_DIR / "README.md",
        SW_HEADER_PATH,
    ]
    for mode in ("mode8", "mode4"):
        for fn in ("w1.mem", "w1.coe", "w2.mem", "w2.coe", "weights_tiled.mem", "weights_tiled.coe", "biases.mem", "biases.coe", "shifts.mem", "test_x_256.mem", "test_h1_256.mem", "test_acc2_256.mem", "test_pred_256.mem"):
            required.append(TVEC_DIR / mode / fn)

    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        print(f"FAIL: Missing exported files: {missing}", file=sys.stderr)
        return 1
    print(f"PASS: Verified all {len(required)} exported .mem/.coe/vector files & sw/model_data.h")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
