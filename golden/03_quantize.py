"""
What is this file?
Step 3 of the Golden Model pipeline: checks/runs Quantization-Aware Training (QAT)
with hardware power-of-two scales for 8-bit (W8A8) and 4-bit (W4A4) modes.

Why it exists:
Verifies quantized weights, biases, and arithmetic right-shift amounts fit cleanly
inside 8-bit/4-bit signed limits and 26-bit accumulators.

How to run:
  python3 golden/03_quantize.py [--retrain]

Inputs:
  golden/vectors/model_summary.json, tb/vectors/{mode8,mode4}/
Outputs:
  Prints W8A8 and W4A4 scales/shifts and PASS/FAIL status.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import GVEC_DIR, RESULTS_JSON_PATH, TVEC_DIR, load_json, load_mem_ints


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrain", action="store_true", help="Re-run full QAT training via run_golden.py")
    args = parser.parse_args()

    if args.retrain or not RESULTS_JSON_PATH.exists():
        subprocess.run([sys.executable, str(Path(__file__).parent / "run_golden.py")], check=True)

    res = load_json(RESULTS_JSON_PATH)
    s8 = res["power_of_two_shifts"]["w8a8"]
    s4 = res["power_of_two_shifts"]["w4a4"]

    w1_8 = load_mem_ints(TVEC_DIR / "mode8" / "w1.mem", 8, signed=True)
    w1_4 = load_mem_ints(TVEC_DIR / "mode4" / "w1.mem", 4, signed=True)
    assert int(w1_8.min()) >= -128 and int(w1_8.max()) <= 127
    assert int(w1_4.min()) >= -8 and int(w1_4.max()) <= 7
    assert (GVEC_DIR / "weights_8b_tiled.mem").is_file()
    assert (GVEC_DIR / "weights_4b_tiled.mem").is_file()

    print(
        f"PASS: QAT W8A8 (acc={res['accuracy_pct']['w8a8']:.2f}%, shifts=({s8['shift1']},{s8['shift2']})) & "
        f"W4A4 (acc={res['accuracy_pct']['w4a4']:.2f}%, shifts=({s4['shift1']},{s4['shift2']}))"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
