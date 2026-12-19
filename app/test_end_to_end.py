"""
Comprehensive End-to-End Test Suite for PS 4 Edge AI Studio (`app/`):
  1. Verifies native C baseline (`app/bin/ps4_c_infer`) builds & runs cleanly
  2. Verifies Verilator RTL engine (`app/bin/ps4_rtl_infer`) compiles from rtl/*.v
  3. Starts the live HTTP server and verifies:
     - HTML UI & static diagram/chart assets
     - Single-sample inference across activity classes in 8b, 4b, and both modes
       via REAL Verilator RTL + C baseline + Python golden reference (0 mismatches)
     - Noise-perturbed vector inference (verifying dynamic vector flow)
     - Batch 100-sample Verilator RTL benchmark + 6x6 confusion matrices
     - Integrated Judge Q&A RAG endpoint
"""

from __future__ import annotations

import json
import sys
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

from server import StudioState, make_handler  # noqa: E402


def _get(url: str) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return resp.status, resp.read()


def _post_json(url: str, payload: dict) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        assert resp.status == 200
        return json.loads(resp.read().decode("utf-8"))


def test_end_to_end_studio_server() -> None:
    state = StudioState()
    assert state.backends.c_ready, f"C backend failed: {state.backends.build_errors}"
    assert state.backends.rtl_ready, f"RTL backend failed: {state.backends.build_errors}"

    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"

    try:
        # 1. HTML + static diagram
        code, html = _get(f"{base}/")
        assert code == 200 and b"PS 4 Edge AI Studio" in html
        code_img, img_bytes = _get(f"{base}/assets/docs/block_diagram.png")
        assert code_img == 200 and len(img_bytes) > 10000

        # 2. Health & overview
        health = json.loads(_get(f"{base}/api/health")[1].decode("utf-8"))
        assert health["ok"] and health["rtl_ready"] and health["c_ready"]
        assert health["n_test_vectors"] == 2947

        ov = json.loads(_get(f"{base}/api/overview")[1].decode("utf-8"))
        assert ov["golden"]["accuracy_pct"]["w8a8"] >= 92.0

        # 3. Single-sample inference across 3 diverse samples via REAL Verilator RTL
        for idx in (0, 55, 115):
            res = _post_json(f"{base}/api/infer", {
                "idx": idx,
                "backend": "rtl_verilator",
                "mode": "both",
                "noise_std": 0.0,
                "trace_feature": 5,
                "trace_neuron": 2,
            })
            assert res["speedup_8b_to_4b"] == 1.935
            r8 = res["results"]["8b"]
            r4 = res["results"]["4b"]
            assert r8["cycles"] == 19106
            assert r4["cycles"] == 9874
            assert r8["dsp0"] == 1 and r4["dsp0"] == 1
            assert r8["rtl_vs_python_exact"] and r4["rtl_vs_python_exact"]
            assert r8["c_baseline"]["bit_exact"] and r4["c_baseline"]["bit_exact"]
            assert len(r8["h1"]) == 64 and len(r8["logits"]) == 6
            assert r8["trace"]["acc_after"] - r8["trace"]["acc_before"] == r8["trace"]["exact_product"]

        # 4. Perturbed custom sensor noise flow
        noisy = _post_json(f"{base}/api/infer", {
            "idx": 10,
            "backend": "rtl_verilator",
            "mode": "both",
            "noise_std": 0.08,
        })
        assert noisy["results"]["8b"]["rtl_vs_python_exact"]
        assert noisy["results"]["4b"]["rtl_vs_python_exact"]

        # 5. Batch 100-sample Verilator RTL benchmark + confusion matrix
        bench = _post_json(f"{base}/api/benchmark", {
            "n_samples": 100,
            "backend": "rtl_verilator",
        })
        assert bench["n_samples"] == 100
        assert bench["mode8"]["mismatches"] == 0
        assert bench["mode4"]["mismatches"] == 0
        assert bench["mode8"]["cycles"] == 19106
        assert bench["mode4"]["cycles"] == 9874
        assert sum(sum(row) for row in bench["cm8"]) == 100
        assert sum(sum(row) for row in bench["cm4"]) == 100

        # 6. Imported real UCI HAR float dataset -> Verilator RTL + C baseline
        f30 = (ROOT / "judge_rag" / "public" / "samples" / "uci_har_real_30_features.txt").read_text().splitlines()
        l30 = [int(x) for x in (ROOT / "judge_rag" / "public" / "samples" / "uci_har_real_30_labels.txt").read_text().split()]
        rows30 = [[float(v) for v in ln.split()] for ln in f30 if ln.strip()]
        imp = _post_json(f"{base}/api/import_eval", {"rows_float": rows30, "labels": l30})
        assert imp["n_samples"] == 30 and imp["backend"] == "rtl_verilator"
        assert imp["mismatches_hw_vs_sw"] == 0 and imp["mode8"]["acc_pct"] == 100.0

        # 7. Integrated RAG offline query
        rag = _post_json(f"{base}/api/rag/ask", {
            "question": "How do you guarantee 0 DSP48E1 slices?",
            "mode": "fast",
            "provider": "offline",
        })
        assert rag["answer"] and len(rag["citations"]) >= 1
    finally:
        srv.shutdown()
        if state.backends._rtl_proc:
            state.backends._rtl_proc.kill()
        if state.backends._c_proc:
            state.backends._c_proc.kill()


def test_zedboard_build_artifacts_present() -> None:
    """Verify Vivado/Vitis board outputs when built; skip honestly in non-Vivado checkouts."""
    artifacts = {
        "bitstream": ROOT / "reports" / "ps4_system_wrapper.bit",
        "xsa": ROOT / "reports" / "ps4_system_wrapper.xsa",
        "elf": ROOT / "sw" / "build" / "ps4_demo_app.elf",
        "boot_bin": ROOT / "sw" / "build" / "BOOT.BIN",
    }
    present = {k: p.is_file() for k, p in artifacts.items()}
    if not any(present.values()):
        pytest.skip(
            "Vivado/Vitis board outputs (.bit/.xsa/.elf/BOOT.BIN) are gitignored and not built in this environment"
        )
    missing = [k for k, ok in present.items() if not ok]
    assert not missing, f"Incomplete ZedBoard build artifacts (missing: {missing})"
