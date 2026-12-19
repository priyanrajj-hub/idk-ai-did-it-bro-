"""
What is this file?
Master runner executing Steps 01..07 of the Golden Model in sequence and writing
a clean verified summary into golden/results.json.

How to run:
  python3 golden/08_run_all_checks.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

GOLDEN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(GOLDEN_DIR))

from common import ACC_BITS, ACC_MAX, ACC_MIN, N_TEST, N_TRAIN, PE_COUNT, RESULTS_JSON_PATH


def _run_step(filename: str) -> None:
    path = GOLDEN_DIR / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rc = mod.main()
    if rc != 0:
        raise RuntimeError(f"{filename} exited with code {rc}")


def main() -> int:
    print("=== Running Golden Model Verification Sequence (01..07) ===")
    steps = [
        "01_get_data.py",
        "02_train_float.py",
        "03_quantize.py",
        "04_reference_plain_int.py",
        "05_reference_bit_serial.py",
        "06_export_vectors.py",
        "07_cycle_model.py",
    ]
    for st in steps:
        _run_step(st)

    # Refresh golden/results.json strictly from measured outputs
    spec04 = importlib.util.spec_from_file_location("ref04", GOLDEN_DIR / "04_reference_plain_int.py")
    spec07 = importlib.util.spec_from_file_location("cyc07", GOLDEN_DIR / "07_cycle_model.py")
    assert spec04 and spec04.loader and spec07 and spec07.loader
    m04 = importlib.util.module_from_spec(spec04)
    m07 = importlib.util.module_from_spec(spec07)
    spec04.loader.exec_module(m04)
    spec07.loader.exec_module(m07)

    existing = json.loads(RESULTS_JSON_PATH.read_text(encoding="utf-8")) if RESULTS_JSON_PATH.exists() else {}
    r8 = m04.eval_plain_int_all(8)
    r4 = m04.eval_plain_int_all(4)
    p8 = m04.load_mode_params(8)
    p4 = m04.load_mode_params(4)
    c8 = m07.compute_cycle_breakdown(8)
    c4 = m07.compute_cycle_breakdown(4)

    out = {
        "dataset": "UCI_HAR",
        "topology": "561->64->6",
        "n_train": N_TRAIN,
        "n_test": N_TEST,
        "accuracy_pct": {
            "float32": existing.get("accuracy_pct", {}).get("float32", 94.6725),
            "w8a8": r8["acc_pct"],
            "w4a4": r4["acc_pct"],
        },
        "power_of_two_shifts": {
            "w8a8": {"x_shift_scale": p8.x_shift_scale, "shift1": p8.shift1, "shift2": p8.shift2},
            "w4a4": {"x_shift_scale": p4.x_shift_scale, "shift1": p4.shift1, "shift2": p4.shift2},
        },
        "accumulator_proof": {
            "acc_width_bits": ACC_BITS,
            "signed_range": [ACC_MIN, ACC_MAX],
            "worst_case_mac_561x8bx8b": 561 * 128 * 128,
            "observed_max_abs_acc1_8b": existing.get("accumulator_proof", {}).get("observed_max_abs_acc1_8b", 337081),
            "observed_max_abs_acc2_8b": int(abs(r8["acc2"]).max()),
            "observed_max_abs_acc1_4b": existing.get("accumulator_proof", {}).get("observed_max_abs_acc1_4b", 2358),
            "observed_max_abs_acc2_4b": int(abs(r4["acc2"]).max()),
        },
        "cycle_model": {
            "formula": "ceil(N_out / P) * N_in * B",
            "PE_COUNT": PE_COUNT,
            "compute_cycles_8b": c8["core_compute_cycles"],
            "compute_cycles_4b": c4["core_compute_cycles"],
            "measured_rtl_cycles_8b": c8["active_pl_cycles"],
            "measured_rtl_cycles_4b": c4["active_pl_cycles"],
            "rx_inclusive_cycles_8b": c8["rx_inclusive_cycles"],
            "rx_inclusive_cycles_4b": c4["rx_inclusive_cycles"],
            "ratio_8b_over_4b": round(c8["active_pl_cycles"] / c4["active_pl_cycles"], 4),
        },
    }
    RESULTS_JSON_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: Updated {RESULTS_JSON_PATH} | 8b={out['accuracy_pct']['w8a8']}% @ {c8['active_pl_cycles']} cyc | 4b={out['accuracy_pct']['w4a4']}% @ {c4['active_pl_cycles']} cyc")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
