"""
Build compact data & visual asset bundle inside judge_rag/ so the Vercel
production deployment serves the complete end-to-end PS 4 Web Application
(hardware + software architecture explorer, bit-exact integer inference +
2,947-sample confusion matrices, WebSerial ZedBoard live telemetry, diagrams,
waveforms, and Judge Q&A RAG).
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
GVEC_DIR = ROOT / "golden" / "vectors"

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


def main() -> int:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Copy verified architecture & waveform diagrams into public/assets/
    assets_to_copy = [
        ROOT / "docs" / "block_diagram.png",
        ROOT / "docs" / "waveforms" / "waveform_4b_vs_8b.png",
        ROOT / "docs" / "waveforms" / "waveform_zoom_detail.png",
        ROOT / "docs" / "waveforms" / "vivado_xsim_overview.png",
        ROOT / "docs" / "waveforms" / "vivado_xsim_zoom_transition.png",
    ]
    for src in assets_to_copy:
        if src.is_file():
            shutil.copy2(src, ASSET_DIR / src.name)

    # 2. Pack all 2,947 UCI HAR quantized test vectors (y_true + x8 + x4) into gzipped binary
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

    # 3. Build model_pack.json with quantized weights, verified reports, architecture metadata & source excerpts
    model_pack = {
        "n_test": 2947,
        "n_features": 561,
        "n_hidden": 64,
        "n_classes": 6,
        "classes": CLASSES,
        "m8": _load_mode(8),
        "m4": _load_mode(4),
        "golden": json.loads((ROOT / "golden" / "results.json").read_text(encoding="utf-8")),
        "vivado": json.loads((ROOT / "reports" / "vivado_metrics.json").read_text(encoding="utf-8")),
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
            "golden/bitserial_ref.py": _excerpt("golden/bitserial_ref.py", max_lines=100),
        },
    }
    pack_path = DATA_DIR / "model_pack.json"
    pack_path.write_text(json.dumps(model_pack), encoding="utf-8")

    print(
        f"Built Vercel bundle: {pack_path} ({pack_path.stat().st_size:,} B), "
        f"{vec_gz} ({vec_gz.stat().st_size:,} B), "
        f"{len(list(ASSET_DIR.glob('*.png')))} PNGs in {ASSET_DIR}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
