"""
Build compact data & visual asset bundle inside judge_rag/ so the Vercel
production deployment serves the complete end-to-end PS 4 Web Application:
  - model_pack.json (W8A8 & W4A4 quantized parameters + reports + source snippets)
  - test_vectors.bin.gz (all 2,947 quantized UCI HAR vectors + true labels)
  - imu_calibrator.json.gz (calibrated 6-channel raw 128x6 IMU -> 561-feature mapper)
  - public/samples/ (real UCI HAR float X_test/y_test snippet + raw 128x6 IMU samples)
  - public/assets/ (architecture & simulation waveform PNGs)
"""

from __future__ import annotations

import base64
import gzip
import json
import shutil
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
JRAG = ROOT / "judge_rag"
DATA_DIR = JRAG / "data"
ASSET_DIR = JRAG / "public" / "assets"
SAMPLE_DIR = JRAG / "public" / "samples"
GVEC_DIR = ROOT / "golden" / "vectors"
UCI_DIR = ROOT / "golden" / "data" / "UCI HAR Dataset"

CLASSES = [
    "WALKING",
    "WALKING_UPSTAIRS",
    "WALKING_DOWNSTAIRS",
    "SITTING",
    "STANDING",
    "LAYING",
]


def _parse_signed_hex(s: str, bits: int) -> int:
    v = int(s, 16)
    sign_bit = 1 << (bits - 1)
    return v - (1 << bits) if (v & sign_bit) else v


def _b64_i8(arr: np.ndarray) -> str:
    return base64.b64encode(arr.astype(np.int8).tobytes()).decode("ascii")


def _b64_i32_le(arr: np.ndarray) -> str:
    return base64.b64encode(arr.astype("<i4").tobytes()).decode("ascii")


def _load_mode(bits: int) -> dict:
    tag = f"{bits}b"
    w1 = np.array(
        [_parse_signed_hex(s, bits) for s in (GVEC_DIR / f"w1_{tag}.mem").read_text().splitlines() if s.strip()],
        dtype=np.int8,
    ).reshape(64, 561)
    w2 = np.array(
        [_parse_signed_hex(s, bits) for s in (GVEC_DIR / f"w2_{tag}.mem").read_text().splitlines() if s.strip()],
        dtype=np.int8,
    ).reshape(6, 64)
    b_all = np.array(
        [_parse_signed_hex(s, 26) for s in (GVEC_DIR / f"biases_{tag}.mem").read_text().splitlines() if s.strip()],
        dtype="<i4",
    )
    shifts = [int(s, 16) for s in (GVEC_DIR / "shifts.mem").read_text().splitlines() if s.strip()]
    s1, s2 = (shifts[0], shifts[1]) if bits == 8 else (shifts[2], shifts[3])
    return {
        "bits": bits,
        "shift1": s1,
        "shift2": s2,
        "x_shift_scale": 7 if bits == 8 else 3,
        "w1_b64": _b64_i8(w1),
        "b1_b64": _b64_i32_le(b_all[:64]),
        "w2_b64": _b64_i8(w2),
        "b2_b64": _b64_i32_le(b_all[64:70]),
    }


def _excerpt(rel_path: str, max_lines: int = 95) -> str:
    p = ROOT / rel_path
    if not p.is_file():
        return ""
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    if len(lines) <= max_lines:
        return "\n".join(lines)
    return "\n".join(lines[:max_lines]) + f"\n// ... ({len(lines) - max_lines} more lines in repo: {rel_path})"


def _load_raw6(split: str) -> np.ndarray:
    d = UCI_DIR / split / "Inertial Signals"
    chans = []
    for name in ("total_acc_x", "total_acc_y", "total_acc_z", "body_gyro_x", "body_gyro_y", "body_gyro_z"):
        chans.append(np.loadtxt(d / f"{name}_{split}.txt", dtype=np.float32))
    return np.stack(chans, axis=-1)


def _extract_6ch_features(win: np.ndarray) -> np.ndarray:
    """Exact same 169 statistical + spectral features implemented in JS for raw 128x6 IMU."""
    ta = win[:, :, 0:3]
    bg = win[:, :, 3:6]
    ga = np.zeros_like(ta)
    g = ta[:, 0, :].copy()
    alpha = 0.0363
    for t in range(ta.shape[1]):
        g = (1.0 - alpha) * g + alpha * ta[:, t, :]
        ga[:, t, :] = g
    for t in range(ta.shape[1] - 1, -1, -1):
        g = (1.0 - alpha) * g + alpha * ta[:, t, :]
        ga[:, t, :] = 0.5 * (ga[:, t, :] + g)
    ba = ta - ga
    baj = np.diff(ba, axis=1, prepend=ba[:, :1, :])
    bgj = np.diff(bg, axis=1, prepend=bg[:, :1, :])

    def stats3(s: np.ndarray) -> np.ndarray:
        mn = s.mean(axis=1)
        sd = s.std(axis=1)
        med = np.median(s, axis=1, keepdims=True)
        md = np.median(np.abs(s - med), axis=1)
        mx = s.max(axis=1)
        mi = s.min(axis=1)
        sma = np.abs(s).sum(axis=2).mean(axis=1, keepdims=True)
        en = (s ** 2).mean(axis=1)
        iqr = np.percentile(s, 75, axis=1) - np.percentile(s, 25, axis=1)
        return np.concatenate([mn, sd, md, mx, mi, sma, en, iqr], axis=1)

    def stats1(m: np.ndarray) -> np.ndarray:
        mn = m.mean(axis=1, keepdims=True)
        sd = m.std(axis=1, keepdims=True)
        mx = m.max(axis=1, keepdims=True)
        mi = m.min(axis=1, keepdims=True)
        en = (m ** 2).mean(axis=1, keepdims=True)
        return np.concatenate([mn, sd, mx, mi, en], axis=1)

    def mag(s: np.ndarray) -> np.ndarray:
        return np.sqrt((s ** 2).sum(axis=2))

    fba = np.abs(np.fft.rfft(ba, axis=1))[:, 1:32, :]
    fbg = np.abs(np.fft.rfft(bg, axis=1))[:, 1:32, :]
    return np.concatenate([
        stats3(ba), stats3(ga), stats3(baj), stats3(bg), stats3(bgj),
        stats1(mag(ba)), stats1(mag(ga)), stats1(mag(bg)),
        stats3(fba), stats3(fbg),
    ], axis=1)


def _build_raw_imu_and_samples() -> None:
    if not (UCI_DIR / "test" / "X_test.txt").is_file():
        print("[bundle] Skipping raw UCI HAR export (golden/data/UCI HAR Dataset not present locally)")
        return

    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    x_tr = np.loadtxt(UCI_DIR / "train" / "X_train.txt", dtype=np.float32)
    x_te = np.loadtxt(UCI_DIR / "test" / "X_test.txt", dtype=np.float32)
    y_te = np.loadtxt(UCI_DIR / "test" / "y_test.txt", dtype=np.int64) - 1  # 0..5

    r_tr = _load_raw6("train")
    r_te = _load_raw6("test")

    # 1. Calibrate compact 6-channel raw 128x6 IMU -> 561 feature mapper using train only
    f_tr = _extract_6ch_features(r_tr)
    mu = f_tr.mean(axis=0).astype(np.float32)
    sd = (f_tr.std(axis=0) + 1e-6).astype(np.float32)
    A = np.hstack([((f_tr - mu) / sd), np.ones((len(f_tr), 1), dtype=np.float32)])
    eye = np.eye(A.shape[1], dtype=np.float64)
    eye[-1, -1] = 0.0
    w_map = np.linalg.solve(A.astype(np.float64).T @ A.astype(np.float64) + 50.0 * eye,
                            A.astype(np.float64).T @ x_tr.astype(np.float64)).astype(np.float16)

    cal_payload = {
        "n_raw_features": int(f_tr.shape[1]),
        "mu_b64": base64.b64encode(mu.astype("<f4").tobytes()).decode("ascii"),
        "sd_b64": base64.b64encode(sd.astype("<f4").tobytes()).decode("ascii"),
        "w_map_f16_b64": base64.b64encode(w_map.astype("<f2").tobytes()).decode("ascii"),
    }
    cal_gz = DATA_DIR / "imu_calibrator.json.gz"
    cal_gz.write_bytes(gzip.compress(json.dumps(cal_payload).encode("utf-8"), compresslevel=9))

    # 2. Export real 30-row UCI HAR float sample file (5 balanced test rows per activity class)
    picked: list[int] = []
    for c in range(6):
        idxs = np.where(y_te == c)[0][:5]
        picked.extend(int(i) for i in idxs)
    feat_lines = [" ".join(f"{float(v):.6f}" for v in x_te[i]) for i in picked]
    lbl_lines = [str(int(y_te[i]) + 1) for i in picked]
    (SAMPLE_DIR / "uci_har_real_30_features.txt").write_text("\n".join(feat_lines) + "\n", encoding="utf-8")
    (SAMPLE_DIR / "uci_har_real_30_labels.txt").write_text("\n".join(lbl_lines) + "\n", encoding="utf-8")

    # 3. Export real 12-row raw 128x6 accelerometer+gyro Inertial Signals pack (2 per activity class)
    raw_picked: list[int] = []
    for c in range(6):
        idxs = np.where(y_te == c)[0][:2]
        raw_picked.extend(int(i) for i in idxs)
    raw_items = [
        {
            "test_idx": i,
            "true_class": int(y_te[i]),
            "true_label": CLASSES[int(y_te[i])],
            "window": np.round(r_te[i], 5).tolist(),
        }
        for i in raw_picked
    ]
    (SAMPLE_DIR / "uci_har_real_12_raw_imu.json").write_text(json.dumps({"samples": raw_items}), encoding="utf-8")
    print(f"[bundle] Exported IMU calibrator {cal_gz} ({cal_gz.stat().st_size:,} B) + real float/raw samples in {SAMPLE_DIR}")


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    assets_to_copy = [
        ROOT / "docs" / "block_diagram.png",
        ROOT / "docs" / "waveforms" / "waveform_4b_vs_8b.png",
        ROOT / "docs" / "waveforms" / "waveform_zoom_detail.png",
        ROOT / "docs" / "waveforms" / "vivado_xsim_overview.png",
        ROOT / "docs" / "waveforms" / "vivado_xsim_zoom_transition.png",
        # Test-case completion screenshots
        ROOT / "docs" / "screenshots" / "23_full_sim_suite_iverilog_verilator_xsim_pass.png",
        ROOT / "docs" / "board_evidence" / "16_c_standalone_bench_300x2_pass.png",
        ROOT / "docs" / "board_evidence" / "15_zedboard_hil_50_of_50_pass_com14.png",
        # PS-PL connection, BD, Vitis & Bootgen screenshots
        ROOT / "docs" / "screenshots" / "15_vivado_block_design_ps4_system.png",
        ROOT / "docs" / "screenshots" / "21_vitis_2026_1_benchmarks_workspace.png",
        ROOT / "docs" / "screenshots" / "22_vitis_bootgen_all_benchmarks_suite_ok.png",
        ROOT / "docs" / "screenshots" / "20_vivado_hw_manager_programmed.png",
        # Timing, 0-DSP48, Utilization & Power completion screenshots
        ROOT / "docs" / "screenshots" / "18_vivado_dsp0_and_timing_combined.png",
        ROOT / "docs" / "screenshots" / "16_vivado_impl_device_timing_1413ns.png",
        ROOT / "docs" / "screenshots" / "24_powershell_dsp0_usedsp_and_util_proof.png",
        ROOT / "docs" / "screenshots" / "25_powershell_timing_wns_and_power_proof.png",
        ROOT / "docs" / "screenshots" / "19_vivado_power_summary_1757w.png",
        ROOT / "docs" / "screenshots" / "05_vivado_post_impl_sim_wrapper.png",
        # Live physical ZedBoard hardware working screenshots
        ROOT / "docs" / "board_evidence" / "05_zedboard_powered_done_leds_lit.jpg",
        ROOT / "docs" / "board_evidence" / "11_zedboard_closeup_leds_done_power.jpg",
        ROOT / "docs" / "board_evidence" / "17_zedboard_all_benchmarks_suite_live_com14.png",
        ROOT / "docs" / "board_evidence" / "08_uart_sw0_4b_vs_8b_toggle.png",
        ROOT / "docs" / "board_evidence" / "10_webserial_live_connected_com14.jpg",
        ROOT / "docs" / "board_evidence" / "13_vercel_live_zedboard_connected_hologram.png",
    ]
    for src in assets_to_copy:
        if src.is_file():
            shutil.copy2(src, ASSET_DIR / src.name)
        else:
            raise FileNotFoundError(f"Missing required bundle asset: {src}")

    x8 = np.array(
        [_parse_signed_hex(s, 8) for s in (GVEC_DIR / "test_x_8b_all.mem").read_text().splitlines() if s.strip()],
        dtype=np.int8,
    )
    x4 = np.array(
        [_parse_signed_hex(s, 8) for s in (GVEC_DIR / "test_x_4b_all.mem").read_text().splitlines() if s.strip()],
        dtype=np.int8,
    )
    y_true = np.array(
        [int(s, 16) for s in (GVEC_DIR / "test_y_true_all.mem").read_text().splitlines() if s.strip()],
        dtype=np.uint8,
    )
    assert x8.size == 2947 * 561
    assert x4.size == 2947 * 561
    assert y_true.size == 2947

    raw_blob = y_true.tobytes() + x8.tobytes() + x4.tobytes()
    vec_gz = DATA_DIR / "test_vectors.bin.gz"
    vec_gz.write_bytes(gzip.compress(raw_blob, compresslevel=9))

    viv_src = ROOT / "reports" / "summary.json"
    if not viv_src.is_file():
        viv_src = ROOT / "reports" / "vivado_metrics.json"
    viv_data = json.loads(viv_src.read_text(encoding="utf-8"))

    model_pack = {
        "n_test": 2947,
        "n_features": 561,
        "n_hidden": 64,
        "n_classes": 6,
        "classes": CLASSES,
        "m8": _load_mode(8),
        "m4": _load_mode(4),
        "golden": json.loads((ROOT / "golden" / "results.json").read_text(encoding="utf-8")),
        "vivado": viv_data,
        "yosys": json.loads((ROOT / "reports" / "yosys_synth_summary.json").read_text(encoding="utf-8")),
        "sims": json.loads((ROOT / "reports" / "sim_results.json").read_text(encoding="utf-8")),
        "code_excerpts": {
            "rtl/bit_serial_serializer_bram.v": _excerpt("rtl/bit_serial_serializer_bram.v"),
            "rtl/bit_serial_pe_array.v": _excerpt("rtl/bit_serial_pe_array.v"),
            "rtl/precision_ctrl_fsm.v": _excerpt("rtl/precision_ctrl_fsm.v"),
            "rtl/post_proc_argmax.v": _excerpt("rtl/post_proc_argmax.v"),
            "rtl/axi_demo_if.v": _excerpt("rtl/axi_demo_if.v"),
            "rtl/ps4_bitserial_top.v": _excerpt("rtl/ps4_bitserial_top.v"),
            "sw/main.c": _excerpt("sw/main.c", max_lines=120),
            "sw/all_benchmarks_suite.c": _excerpt("sw/all_benchmarks_suite.c", max_lines=155),
            "sw/ps4_c_infer.h": _excerpt("sw/ps4_c_infer.h", max_lines=100),
            "golden/bitserial_ref.py": _excerpt("golden/bitserial_ref.py", max_lines=100),
        },
    }
    pack_path = DATA_DIR / "model_pack.json"
    pack_path.write_text(json.dumps(model_pack), encoding="utf-8")

    _build_raw_imu_and_samples()

    n_img = len(list(ASSET_DIR.glob("*.png"))) + len(list(ASSET_DIR.glob("*.jpg")))
    print(
        f"Built Vercel bundle: {pack_path} ({pack_path.stat().st_size:,} B), "
        f"{vec_gz} ({vec_gz.stat().st_size:,} B), "
        f"{n_img} PNG/JPG assets in {ASSET_DIR}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
