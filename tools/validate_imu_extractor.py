"""
Validate the exact JavaScript 128x6 raw IMU -> 561 feature extractor
(`judge_rag/lib/ps4_engine.mjs :: extractRaw6ImuTo561Float`) against the official
UCI HAR processed 561-feature vectors (`golden/data/UCI HAR Dataset/test/X_test.txt`)
on all samples in `judge_rag/public/samples/uci_har_real_12_raw_imu.json`.

Writes observed feature error metrics & end-to-end classification accuracy to
`reports/imu_validation.json` (never hardcoded).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
UCI_TEST = ROOT / "golden" / "data" / "UCI HAR Dataset" / "test" / "X_test.txt"
SAMPLES_JSON = ROOT / "judge_rag" / "public" / "samples" / "uci_har_real_12_raw_imu.json"
OUT_JSON = ROOT / "reports" / "imu_validation.json"


def main() -> int:
    if not SAMPLES_JSON.is_file():
        print(f"ERROR: Missing bundled samples at {SAMPLES_JSON}", file=sys.stderr)
        return 1
    if not UCI_TEST.is_file():
        print(f"ERROR: Missing UCI HAR X_test.txt at {UCI_TEST}", file=sys.stderr)
        return 1

    raw_pack = json.loads(SAMPLES_JSON.read_text(encoding="utf-8"))
    samples = raw_pack["samples"]
    x_test = np.loadtxt(UCI_TEST, dtype=np.float64)

    js_probe = (
        'import { readFileSync } from "node:fs";'
        'import { extractRaw6ImuTo561Float, quantizeFloatRow, inferBitSerialAndSW } from "./judge_rag/lib/ps4_engine.mjs";'
        'const pack = JSON.parse(readFileSync("./judge_rag/public/samples/uci_har_real_12_raw_imu.json", "utf8"));'
        'const out = pack.samples.map(s => {'
        '  const f = extractRaw6ImuTo561Float(s.window);'
        '  const x8 = quantizeFloatRow(f, 8);'
        '  const x4 = quantizeFloatRow(f, 4);'
        '  const r8 = inferBitSerialAndSW(x8, "8b", s.true_class);'
        '  const r4 = inferBitSerialAndSW(x4, "4b", s.true_class);'
        '  return { test_idx: s.test_idx, true_class: s.true_class, feat561: f, pred8: r8.pred_class, pred4: r4.pred_class };'
        '});'
        'process.stdout.write(JSON.stringify(out));'
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_probe],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    js_results = json.loads(proc.stdout)

    abs_errs = []
    sq_errs = []
    corrs = []
    ok8 = 0
    ok4 = 0
    per_sample = []

    for item in js_results:
        idx = int(item["test_idx"])
        est = np.asarray(item["feat561"], dtype=np.float64)
        ref = x_test[idx]
        diff = np.abs(est - ref)
        max_e = float(np.max(diff))
        mean_e = float(np.mean(diff))
        rmse = float(np.sqrt(np.mean((est - ref) ** 2)))
        corr = float(np.corrcoef(est, ref)[0, 1])

        abs_errs.append(diff)
        sq_errs.append((est - ref) ** 2)
        corrs.append(corr)
        if int(item["pred8"]) == int(item["true_class"]):
            ok8 += 1
        if int(item["pred4"]) == int(item["true_class"]):
            ok4 += 1

        per_sample.append({
            "test_idx": idx,
            "true_class": int(item["true_class"]),
            "max_abs_err": round(max_e, 5),
            "mean_abs_err": round(mean_e, 5),
            "rmse": round(rmse, 5),
            "pearson_r": round(corr, 4),
            "pred8": int(item["pred8"]),
            "pred4": int(item["pred4"]),
        })

    all_diff = np.concatenate(abs_errs)
    all_sq = np.concatenate(sq_errs)
    n = len(samples)

    report = {
        "source": "judge_rag/lib/ps4_engine.mjs :: extractRaw6ImuTo561Float (6-axis software-side demo input)",
        "reference": "golden/data/UCI HAR Dataset/test/X_test.txt",
        "n_samples": n,
        "max_abs_error": round(float(np.max(all_diff)), 5),
        "mean_abs_error": round(float(np.mean(all_diff)), 5),
        "rmse": round(float(np.sqrt(np.mean(all_sq))), 5),
        "mean_pearson_r": round(float(np.mean(corrs)), 4),
        "w8a8_acc_pct": round(100.0 * ok8 / n, 2),
        "w8a8_correct": ok8,
        "w4a4_acc_pct": round(100.0 * ok4 / n, 2),
        "w4a4_correct": ok4,
        "per_sample": per_sample,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        f"[imu-validate] N={n} samples | max_abs_err={report['max_abs_error']} | "
        f"mean_abs_err={report['mean_abs_error']} | RMSE={report['rmse']} | "
        f"r={report['mean_pearson_r']} | 8b={ok8}/{n} ({report['w8a8_acc_pct']}%) | "
        f"4b={ok4}/{n} ({report['w4a4_acc_pct']}%)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
