"""
Live End-to-End Real Dataset Test:
  1. Loads the ACTUAL downloaded UCI HAR dataset from golden/data/UCI HAR Dataset/test/
     (`X_test.txt` 2,947 x 561 floats, `y_test.txt`, and `Inertial Signals/*`).
  2. Live-tests the LOCAL Verilator RTL + -O2 C Baseline Studio (`app/server.py` /api/import_eval)
     on real raw float rows across all 6 activity classes, verifying 0 RTL/C/Golden mismatches.
  3. Live-tests the DEPLOYED VERCEL app (`/api/import_eval`) on real X_test.txt float batches
     (including all 2,947 test vectors chunked) and raw 128x6 Inertial Signals windows.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
UCI = ROOT / "golden" / "data" / "UCI HAR Dataset"
sys.path.insert(0, str(ROOT / "app"))

from server import StudioState, make_handler  # noqa: E402


def _post_json(url: str, payload: dict, timeout: float = 60.0) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        assert resp.status == 200
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Live-test local Verilator Studio & live Vercel app on imported real UCI HAR data")
    ap.add_argument("--n-verilator", type=int, default=300, help="Number of real X_test.txt float rows to feed live into Verilator RTL server")
    ap.add_argument("--vercel-url", default="https://ps4-judge-rag.vercel.app", help="Live Vercel URL to test")
    ap.add_argument("--skip-vercel", action="store_true")
    args = ap.parse_args()

    if not (UCI / "test" / "X_test.txt").is_file():
        print(f"ERROR: Real dataset not found at {UCI}", file=sys.stderr)
        return 1

    print(f"[1/3] Loading raw UCI HAR dataset from {UCI} ...")
    x_te = np.loadtxt(UCI / "test" / "X_test.txt", dtype=np.float32)
    y_te = np.loadtxt(UCI / "test" / "y_test.txt", dtype=np.int64)  # 1..6 raw labels
    assert x_te.shape == (2947, 561) and y_te.shape == (2947,)

    # Pick stratified indices covering all 6 classes cleanly if N < 2947
    n_v = max(1, min(2947, args.n_verilator))
    if n_v < 2947:
        per = max(1, n_v // 6)
        idxs: list[int] = []
        for c in range(1, 7):
            idxs.extend(int(i) for i in np.where(y_te == c)[0][:per])
        idxs = idxs[:n_v]
    else:
        idxs = list(range(2947))

    print(f"[2/3] Live-testing LOCAL Verilator RTL Studio on {len(idxs)} real X_test.txt float rows ...")
    state = StudioState()
    assert state.backends.rtl_ready and state.backends.c_ready
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    local_base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        res_loc = _post_json(
            f"{local_base}/api/import_eval",
            {
                "rows_float": [[round(float(v), 6) for v in x_te[i]] for i in idxs],
                "labels": [int(y_te[i]) for i in idxs],
            },
            timeout=120.0,
        )
        assert res_loc["backend"] == "rtl_verilator"
        assert res_loc["mismatches_hw_vs_sw"] == 0
        print(
            f"  PASS Local Verilator RTL Studio: n={res_loc['n_samples']} | "
            f"8b={res_loc['mode8']['correct']}/{res_loc['n_samples']} ({res_loc['mode8']['acc_pct']}%) | "
            f"4b={res_loc['mode4']['correct']}/{res_loc['n_samples']} ({res_loc['mode4']['acc_pct']}%) | "
            f"0 Verilator/ARM-C/Python mismatches ({res_loc['elapsed_ms']} ms)"
        )
    finally:
        srv.shutdown()

    if args.skip_vercel:
        return 0

    print(f"[3/3] Live-testing VERCEL Deployment ({args.vercel_url}) on ALL 2,947 real X_test.txt rows + Raw 128x6 IMU ...")
    ok8_tot = 0
    ok4_tot = 0
    mism_tot = 0
    t0 = time.perf_counter()
    for start in range(0, 2947, 250):
        end = min(2947, start + 250)
        res_v = _post_json(
            f"{args.vercel_url}/api/import_eval",
            {
                "rows_float": np.round(x_te[start:end], 6).tolist(),
                "labels": y_te[start:end].tolist(),
            },
            timeout=60.0,
        )
        ok8_tot += res_v["mode8"]["correct"]
        ok4_tot += res_v["mode4"]["correct"]
        mism_tot += res_v["mismatches_hw_vs_sw"]
    el_s = round(time.perf_counter() - t0, 2)
    assert ok8_tot == 2796 and ok4_tot == 2806 and mism_tot == 0, f"Unexpected Vercel totals: {ok8_tot}, {ok4_tot}, {mism_tot}"
    print(
        f"  PASS Live Vercel 2,947-row X_test.txt upload: "
        f"8b={ok8_tot}/2947 ({100*ok8_tot/2947:.2f}%) | "
        f"4b={ok4_tot}/2947 ({100*ok4_tot/2947:.2f}%) | "
        f"mismatches={mism_tot} | total={el_s}s"
    )

    # Also test live Vercel on 120 real raw 128x6 Inertial Signals windows (20 per class)
    chans = []
    d_in = UCI / "test" / "Inertial Signals"
    for nm in ("total_acc_x", "total_acc_y", "total_acc_z", "body_gyro_x", "body_gyro_y", "body_gyro_z"):
        chans.append(np.loadtxt(d_in / f"{nm}_test.txt", dtype=np.float32))
    raw6 = np.stack(chans, axis=-1)  # (2947, 128, 6)
    raw_idxs: list[int] = []
    for c in range(1, 7):
        raw_idxs.extend(int(i) for i in np.where(y_te == c)[0][:20])
    res_raw = _post_json(
        f"{args.vercel_url}/api/import_eval",
        {
            "rows_raw_imu": np.round(raw6[raw_idxs], 5).tolist(),
            "labels": [int(y_te[i]) for i in raw_idxs],
        },
        timeout=60.0,
    )
    assert res_raw["mismatches_hw_vs_sw"] == 0
    print(
        f"  PASS Live Vercel Raw 128x6 Inertial Signals (N={res_raw['n_samples']}, 20/class): "
        f"8b={res_raw['mode8']['correct']}/{res_raw['n_samples']} ({res_raw['mode8']['acc_pct']}%) | "
        f"4b={res_raw['mode4']['correct']}/{res_raw['n_samples']} ({res_raw['mode4']['acc_pct']}%) | mismatches=0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
