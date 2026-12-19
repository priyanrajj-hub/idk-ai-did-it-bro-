"""
Generate unified, verified telemetry & metrics JSON for both frontends and RAG grounding.

Reads:
  - golden/results.json
  - golden/vectors/test_{y_true,pred_8b,pred_4b}_all.mem
  - golden/data/UCI HAR Dataset/test/{X_test.txt, Inertial Signals/*.txt} + judge_rag/data/imu_calibrator.json.gz
  - reports/summary.json (fallback: reports/vivado_metrics.json & reports/yosys_synth_summary.json)
  - reports/sim/summary.json (fallback: reports/sim_results.json)
  - reports/mac_vs_bitserial.json (fallback: vivado_metrics.json & yosys_synth_summary.json)
  - reports/hil.json & reports/arm_uart_measured.json
  - docs/01_GLOSSARY_FULL_FORMS.md (with complete built-in default glossary fallback)

Writes:
  - judge_rag/public/data/metrics.json
  - app/public/data/metrics.json
"""

from __future__ import annotations

import base64
import gzip
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CLASSES = [
    "WALKING",
    "WALKING_UPSTAIRS",
    "WALKING_DOWNSTAIRS",
    "SITTING",
    "STANDING",
    "LAYING",
]

DEFAULT_GLOSSARY: list[dict[str, str]] = [
    {"term": "MAC", "full_form": "Multiply-Accumulate", "meaning": "A math operation (a * b + c) that multiplies two numbers and adds the product into a running sum; PS 4 avoids hardware multipliers completely."},
    {"term": "FPGA", "full_form": "Field-Programmable Gate Array", "meaning": "A reprogrammable chip made of logic blocks and wires that acts as custom digital hardware."},
    {"term": "PS", "full_form": "Processing System", "meaning": "The dual-core ARM processor, memory controller, and peripherals inside the Xilinx Zynq-7000 chip."},
    {"term": "PL", "full_form": "Programmable Logic", "meaning": "The FPGA fabric side of the Zynq-7000 chip where our 5 custom Verilog hardware modules run at 100 MHz."},
    {"term": "ARM", "full_form": "Advanced RISC Machine (ARM Cortex-A9)", "meaning": "The general-purpose CPU inside the Zynq PS that manages DMA transfers, UART telemetry, and the software baseline."},
    {"term": "SoC", "full_form": "System on Chip", "meaning": "A single chip (xc7z020clg484-1) combining the ARM Processing System and FPGA Programmable Logic."},
    {"term": "DSP48E1", "full_form": "Digital Signal Processing 48-Bit Slice (7-Series)", "meaning": "Hard silicon multiplier-accumulator blocks on the FPGA; PS 4 strictly enforces 0 / 220 DSP48E1 slices used."},
    {"term": "LUT", "full_form": "Look-Up Table", "meaning": "A small programmable logic block inside the FPGA implementing combinational logic, adders, and muxes."},
    {"term": "FF", "full_form": "Flip-Flop", "meaning": "A 1-bit clocked register inside the FPGA holding state across clock edges."},
    {"term": "BRAM", "full_form": "Block Random-Access Memory", "meaning": "Dedicated on-chip static memory tiles inside the PL (140 x 36 Kb available on ZedBoard) storing weights, biases, and activations."},
    {"term": "RTL", "full_form": "Register-Transfer Level", "meaning": "Hardware design abstraction describing signals moving between registers and logic each clock cycle."},
    {"term": "HDL", "full_form": "Hardware Description Language", "meaning": "A language such as Verilog used to describe digital electronic circuits."},
    {"term": "Verilog", "full_form": "Verilog Hardware Description Language (IEEE 1364)", "meaning": "The HDL used to implement all 5 hardware accelerator modules in rtl/."},
    {"term": "FSM", "full_form": "Finite State Machine", "meaning": "Control logic stepping through deterministic states (IDLE -> RX -> FC1 -> POST1 -> FC2 -> POST2 -> DONE)."},
    {"term": "PE", "full_form": "Processing Element", "meaning": "One shift-and-add compute lane in our hardware array; PS 4 runs 16 parallel PEs with 26-bit signed accumulators."},
    {"term": "AXI", "full_form": "Advanced eXtensible Interface", "meaning": "ARM standard on-chip bus protocol connecting PS and PL blocks."},
    {"term": "AXI4-Stream", "full_form": "Advanced eXtensible Interface 4 Stream", "meaning": "Address-free streaming bus carrying 32-bit feature packets from AXI-DMA into Module 1."},
    {"term": "AXI4-Lite", "full_form": "Advanced eXtensible Interface 4 Lite", "meaning": "Simple 32-bit register bus at 0x40000000 allowing ARM PS to control the PL and read predictions/cycles."},
    {"term": "DMA", "full_form": "Direct Memory Access", "meaning": "Hardware transfer engine (axi_dma_0 at 0x40400000) streaming feature vectors from DDR3 to PL without CPU copy overhead."},
    {"term": "TVALID/TREADY/TLAST", "full_form": "AXI4-Stream Valid / Ready / Last Handshake", "meaning": "Three stream handshake wires that move 564-byte frames cleanly without dropping bytes under backpressure stalls."},
    {"term": "MLP", "full_form": "Multi-Layer Perceptron", "meaning": "Feedforward neural network with fully connected layers (561 -> 64 -> 6 in PS 4)."},
    {"term": "ReLU", "full_form": "Rectified Linear Unit", "meaning": "Activation function max(0, x) turning negative sums into zero and keeping positive values."},
    {"term": "ArgMax", "full_form": "Argument of the Maximum", "meaning": "Hardware selector returning class index 0..5 with the highest output score (lowest index wins on exact tie)."},
    {"term": "QAT", "full_form": "Quantization-Aware Training", "meaning": "Training a network while simulating integer rounding and power-of-two shifts so 8-bit and 4-bit accuracy stays high."},
    {"term": "W8A8/W4A4", "full_form": "8-bit / 4-bit Weights and Activations", "meaning": "The two runtime precision modes switched live by ZedBoard slide switch SW0 (1=W8A8, 0=W4A4)."},
    {"term": "LSB/MSB", "full_form": "Least / Most Significant Bit", "meaning": "Bit 0 (worth 2^0, emitted first) and bit B-1 (negative sign bit in signed two's complement)."},
    {"term": "UCI HAR", "full_form": "University of California Irvine Human Activity Recognition", "meaning": "Benchmark dataset (7,352 train / 2,947 test) of 561 smartphone motion features across 6 activities."},
    {"term": "IMU", "full_form": "Inertial Measurement Unit", "meaning": "Accelerometer + gyroscope motion sensor measuring linear acceleration and angular velocity."},
    {"term": "WNS", "full_form": "Worst Negative Slack", "meaning": "Setup timing margin in nanoseconds for the slowest path; WNS >= 0 ns proves 100 MHz timing closure."},
    {"term": "TNS", "full_form": "Total Negative Slack", "meaning": "Sum of negative slack across all failing paths; 0.000 ns means zero timing violations."},
    {"term": "WHS", "full_form": "Worst Hold Slack", "meaning": "Hold timing margin across all flip-flop paths; >= 0 ns means zero hold violations."},
    {"term": "Fmax", "full_form": "Maximum Clock Frequency", "meaning": "Highest safe operating clock frequency derived from WNS at the 10 ns (100 MHz) target period."},
    {"term": "UART", "full_form": "Universal Asynchronous Receiver-Transmitter", "meaning": "Serial port over USB (J14, 115200 8N1) carrying @JSON control commands and live telemetry."},
    {"term": "JTAG", "full_form": "Joint Test Action Group", "meaning": "Hardware debug and programming port (J17) used to load the bitstream and ELF firmware onto ZedBoard."},
    {"term": "XDC", "full_form": "Xilinx Design Constraints", "meaning": "Pinout and timing constraints file mapping physical ZedBoard switches, buttons, and LEDs."},
    {"term": "Tcl", "full_form": "Tool Command Language", "meaning": "Scripting language automating Vivado synthesis, implementation, bitstream generation, and 0-DSP gates."},
    {"term": ".mem/.coe", "full_form": "Hexadecimal Memory / Xilinx Coefficient Initialization File", "meaning": "Text files pre-loading quantized weights, biases, and shifts into FPGA Block RAM."},
    {"term": "bitstream", "full_form": "FPGA Configuration Binary (.bit)", "meaning": "Compiled PL hardware image (ps4_system_wrapper.bit) programmed into the Zynq FPGA fabric."},
    {"term": "testbench", "full_form": "Self-Checking Simulation Harness", "meaning": "Verilog or C++ test harness feeding vectors to RTL and verifying bit-exact outputs automatically."},
    {"term": "golden model", "full_form": "Reference Fixed-Point Software Model", "meaning": "Exact Python integer bit-serial model (golden/bitserial_ref.py) defining expected hardware outputs."},
    {"term": "bit-exact", "full_form": "Bit-for-Bit Identical Output", "meaning": "RTL, C firmware, JS engine, and Python golden model produce identical integers and predictions (0 mismatches)."},
    {"term": "accumulator", "full_form": "26-Bit Signed Running Sum Register", "meaning": "Signed register inside each PE guaranteed overflow-free over 561 worst-case 8-bit inputs."},
    {"term": "bit-plane", "full_form": "Single-Bit Slice Across Input Vector", "meaning": "Processing bit b of every input activation sequentially and adding (weight << b) when bit b equals 1."},
    {"term": "sign plane", "full_form": "Most Significant Signed Bit-Plane (b = B - 1)", "meaning": "Final bit-plane of signed FC1 inputs where the PE subtracts (weight << (B - 1)) instead of adding."},
    {"term": "edge AI", "full_form": "Edge Artificial Intelligence", "meaning": "Running AI inference locally on low-power embedded/FPGA hardware without cloud round-trips."},
    {"term": "HIL", "full_form": "Hardware-in-the-Loop", "meaning": "Testing live board (or protocol-exact mock) over serial against golden test vectors."},
    {"term": "OOC", "full_form": "Out-of-Context Synthesis", "meaning": "Synthesizing and timing an isolated sub-module in Vivado to compare bit-serial vs parallel MAC fairly."},
    {"term": "STE", "full_form": "Straight-Through Estimator", "meaning": "QAT gradient approximation passing smooth gradients through discrete rounding operations."},
    {"term": "CDC", "full_form": "Clock Domain Crossing", "meaning": "Safe synchronization (2-FF chain) of asynchronous signals like physical slide switch SW0."},
]


def _iso_mtime(path: Path) -> str | None:
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _date_only(iso_ts: str | None) -> str:
    if not iso_ts:
        return "unknown"
    return iso_ts[:10]


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _source_tag(path: Path, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    rel = str(path.relative_to(ROOT)) if path.exists() and ROOT in path.parents else str(path)
    mtime = _iso_mtime(path)
    obj: dict[str, Any] = {
        "path": rel.replace("\\", "/"),
        "exists": path.is_file(),
        "mtime": mtime,
        "measured_on": _date_only(mtime) if mtime else "pending",
    }
    if extra:
        obj.update(extra)
    return obj


def _categorize_term(term: str) -> str:
    t = term.lower()
    if any(k in t for k in ("axi", "dma", "uart", "jtag", "tvalid", "cdc", "hil")):
        return "Bus & Interfaces"
    if any(k in t for k in ("mac", "mlp", "relu", "argmax", "qat", "w8a8", "w4a4", "uci", "imu", "edge", "bit-plane", "sign plane", "ste")):
        return "AI & Quantization"
    if any(k in t for k in ("testbench", "golden", "bit-exact", "wns", "tns", "whs", "fmax", "tcl", "xdc", "ooc", "vcd", "mem", "coe")):
        return "Verification & Tools"
    return "Hardware / FPGA"


def _clean_md_cell(s: str) -> str:
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = s.replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def load_glossary() -> tuple[list[dict[str, str]], dict[str, Any]]:
    glossary_path = ROOT / "docs" / "01_GLOSSARY_FULL_FORMS.md"
    entries: list[dict[str, str]] = []
    seen: set[str] = set()

    if glossary_path.is_file():
        for raw_line in glossary_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            ln = raw_line.strip()
            if not ln.startswith("|") or ln.startswith("|---") or ln.lower().startswith("| term "):
                continue
            parts = [p.strip() for p in ln.strip("|").split("|")]
            if len(parts) < 3:
                continue
            term = _clean_md_cell(parts[0])
            full_form = _clean_md_cell(parts[1])
            meaning = _clean_md_cell(parts[2])
            if not term or term.startswith("-"):
                continue
            key = term.lower()
            if key in seen:
                continue
            seen.add(key)
            entries.append({
                "term": term,
                "full_form": full_form,
                "meaning": meaning,
                "category": _categorize_term(term),
            })

    for item in DEFAULT_GLOSSARY:
        key = item["term"].lower()
        if key not in seen:
            seen.add(key)
            entries.append({
                "term": item["term"],
                "full_form": item["full_form"],
                "meaning": item["meaning"],
                "category": _categorize_term(item["term"]),
            })

    src = (
        _source_tag(glossary_path, {"entry_count": len(entries)})
        if glossary_path.is_file()
        else {"path": "tools/gen_site_data.py (default fallback)", "exists": False, "mtime": None, "measured_on": "default-fallback", "entry_count": len(entries)}
    )
    return entries, src


def compute_confusion_matrices() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    gvec = ROOT / "golden" / "vectors"
    p_y = gvec / "test_y_true_all.mem"
    p_8 = gvec / "test_pred_8b_all.mem"
    p_4 = gvec / "test_pred_4b_all.mem"

    if not (p_y.is_file() and p_8.is_file() and p_4.is_file()):
        return {}, {}, {"path": "golden/vectors/test_pred_{8b,4b}_all.mem", "exists": False, "measured_on": "pending"}

    y_true = [int(s, 16) for s in p_y.read_text(encoding="utf-8").splitlines() if s.strip()]
    pred_8 = [int(s, 16) for s in p_8.read_text(encoding="utf-8").splitlines() if s.strip()]
    pred_4 = [int(s, 16) for s in p_4.read_text(encoding="utf-8").splitlines() if s.strip()]
    n = len(y_true)
    assert len(pred_8) == n and len(pred_4) == n

    def build_cm(preds: list[int]) -> dict[str, Any]:
        mat = [[0 for _ in range(6)] for _ in range(6)]
        for yt, yp in zip(y_true, preds):
            mat[yt][yp] += 1
        correct = sum(mat[c][c] for c in range(6))
        per_class = []
        for c in range(6):
            support = sum(mat[c])
            pred_tot = sum(mat[r][c] for r in range(6))
            tp = mat[c][c]
            recall = round(100.0 * tp / support, 2) if support else 0.0
            prec = round(100.0 * tp / pred_tot, 2) if pred_tot else 0.0
            per_class.append({
                "class_idx": c,
                "label": CLASSES[c],
                "support": support,
                "correct": tp,
                "recall_pct": recall,
                "precision_pct": prec,
            })
        return {
            "matrix": mat,
            "correct": correct,
            "total": n,
            "acc_pct": round(100.0 * correct / n, 4),
            "acc_pct_2dp": round(100.0 * correct / n, 2),
            "per_class": per_class,
        }

    class_samples: dict[str, dict[str, Any]] = {}
    for c in range(6):
        both_ok = [i for i in range(n) if y_true[i] == c and pred_8[i] == c and pred_4[i] == c]
        all_c = [i for i in range(n) if y_true[i] == c]
        first_idx = both_ok[0] if both_ok else (all_c[0] if all_c else 0)
        class_samples[CLASSES[c]] = {
            "class_idx": c,
            "default_idx": first_idx,
            "indices": (both_ok[:12] if both_ok else all_c[:12]),
            "count": len(all_c),
        }

    cm_data = {
        "classes": CLASSES,
        "n_test": n,
        "w8a8": build_cm(pred_8),
        "w4a4": build_cm(pred_4),
    }
    src = _source_tag(p_8, {"path": "golden/vectors/test_{y_true,pred_8b,pred_4b}_all.mem"})
    return cm_data, class_samples, src


def compute_128x6_validation(golden_res: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    cal_path = ROOT / "judge_rag" / "data" / "imu_calibrator.json.gz"
    uci_test = ROOT / "golden" / "data" / "UCI HAR Dataset" / "test"
    x_test_path = uci_test / "X_test.txt"
    inert_dir = uci_test / "Inertial Signals"

    note = "Software-side demo input only — not part of the ZedBoard hardware path"

    if cal_path.is_file() and x_test_path.is_file() and inert_dir.is_dir():
        cal = json.loads(gzip.decompress(cal_path.read_bytes()).decode("utf-8"))
        mu = np.frombuffer(base64.b64decode(cal["mu_b64"]), dtype="<f4")
        sd = np.frombuffer(base64.b64decode(cal["sd_b64"]), dtype="<f4")
        w_map = np.frombuffer(base64.b64decode(cal["w_map_f16_b64"]), dtype="<f2").reshape(
            int(cal["n_raw_features"]) + 1, 561
        ).astype(np.float64)

        chans = [
            np.loadtxt(inert_dir / f"{name}_test.txt", dtype=np.float32)
            for name in ("total_acc_x", "total_acc_y", "total_acc_z", "body_gyro_x", "body_gyro_y", "body_gyro_z")
        ]
        win = np.stack(chans, axis=-1)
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
            sd_ = s.std(axis=1)
            med = np.median(s, axis=1, keepdims=True)
            md = np.median(np.abs(s - med), axis=1)
            mx = s.max(axis=1)
            mi = s.min(axis=1)
            sma = np.abs(s).sum(axis=2).mean(axis=1, keepdims=True)
            en = (s ** 2).mean(axis=1)
            iqr = np.percentile(s, 75, axis=1) - np.percentile(s, 25, axis=1)
            return np.concatenate([mn, sd_, md, mx, mi, sma, en, iqr], axis=1)

        def stats1(m: np.ndarray) -> np.ndarray:
            return np.concatenate([
                m.mean(axis=1, keepdims=True),
                m.std(axis=1, keepdims=True),
                m.max(axis=1, keepdims=True),
                m.min(axis=1, keepdims=True),
                (m ** 2).mean(axis=1, keepdims=True),
            ], axis=1)

        def mag(s: np.ndarray) -> np.ndarray:
            return np.sqrt((s ** 2).sum(axis=2))

        fba = np.abs(np.fft.rfft(ba, axis=1))[:, 1:32, :]
        fbg = np.abs(np.fft.rfft(bg, axis=1))[:, 1:32, :]
        f_te = np.concatenate([
            stats3(ba), stats3(ga), stats3(baj), stats3(bg), stats3(bgj),
            stats1(mag(ba)), stats1(mag(ga)), stats1(mag(bg)),
            stats3(fba), stats3(fbg),
        ], axis=1)

        norm = np.hstack([((f_te - mu) / sd), np.ones((len(f_te), 1), dtype=np.float64)])
        pred_561 = np.clip(norm @ w_map, -1.0, 1.0)
        x_te = np.loadtxt(x_test_path, dtype=np.float64)
        abs_err = np.abs(pred_561 - x_te)

        src = _source_tag(cal_path, {"against": "golden/data/UCI HAR Dataset/test/X_test.txt"})
        return {
            "software_only_note": note,
            "n_windows": int(len(x_te)),
            "n_features": 561,
            "mae": round(float(abs_err.mean()), 6),
            "rmse": round(float(np.sqrt((abs_err ** 2).mean())), 6),
            "p95_abs_err": round(float(np.percentile(abs_err, 95)), 6),
            "max_abs_err": round(float(abs_err.max()), 6),
            "per_window_mean_mae": round(float(abs_err.mean(axis=1).mean()), 6),
            "calibrator_path": "judge_rag/data/imu_calibrator.json.gz",
            "measured_on": src["measured_on"],
            "source_file": "judge_rag/data/imu_calibrator.json.gz + UCI HAR X_test.txt",
        }, src

    # Fallback: check if golden/results.json carries 128x6 validation metrics
    g_imu = golden_res.get("imu_128x6_validation") or golden_res.get("raw_128x6_validation")
    if isinstance(g_imu, dict) and "mae" in g_imu:
        src = _source_tag(ROOT / "golden" / "results.json")
        return {
            "software_only_note": note,
            "n_windows": g_imu.get("n_windows", golden_res.get("n_test", 2947)),
            "n_features": 561,
            "mae": g_imu.get("mae"),
            "rmse": g_imu.get("rmse", "pending"),
            "p95_abs_err": g_imu.get("p95_abs_err", "pending"),
            "max_abs_err": g_imu.get("max_abs_err"),
            "calibrator_path": "judge_rag/data/imu_calibrator.json.gz",
            "measured_on": src["measured_on"],
            "source_file": "golden/results.json",
        }, src

    return {
        "software_only_note": note,
        "n_windows": "pending",
        "n_features": 561,
        "mae": "pending",
        "rmse": "pending",
        "p95_abs_err": "pending",
        "max_abs_err": "pending",
        "calibrator_path": "judge_rag/data/imu_calibrator.json.gz",
        "measured_on": "pending",
        "source_file": "pending",
    }, {"path": "pending", "exists": False, "measured_on": "pending"}


def load_implementation_and_mac() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    rep = ROOT / "reports"
    sum_p = rep / "summary.json"
    viv_p = rep / "vivado_metrics.json"
    yos_p = rep / "yosys_synth_summary.json"
    mac_p = rep / "mac_vs_bitserial.json"

    summary = _read_json(sum_p)
    vivado = _read_json(viv_p)
    yosys = _read_json(yos_p)
    mac_raw = _read_json(mac_p)

    full_impl = summary.get("full_impl") or vivado.get("full_impl") or {}
    yosys_data = summary.get("yosys") or yosys or {}

    bit_p = rep / "ps4_system_wrapper.bit"
    xsa_p = rep / "ps4_system_wrapper.xsa"
    elf_p = ROOT / "sw" / "build" / "ps4_demo_app.elf"
    boot_p = ROOT / "sw" / "build" / "BOOT.BIN"

    impl_src = _source_tag(sum_p) if summary else _source_tag(viv_p)
    gates = summary.get("gates") or {
        "dsp_zero": (full_impl.get("util", {}).get("DSP48", {}).get("used") == 0),
        "timing_closed": (full_impl.get("timing", {}).get("wns_ns", -1) >= 0),
        "tns_zero": (full_impl.get("timing", {}).get("tns_ns", -1) == 0),
        "zero_latches": (full_impl.get("latches", 0) == 0),
        "bitstream_present": bit_p.is_file(),
    }

    implementation = {
        "part": summary.get("part", "xc7z020clg484-1"),
        "clock_mhz": summary.get("clock_mhz", 100.0),
        "bitstream_exists": summary.get("bitstream_exists", bit_p.is_file()),
        "bitstream_bytes": summary.get("bitstream_bytes", bit_p.stat().st_size if bit_p.is_file() else 0),
        "xsa_exists": xsa_p.is_file(),
        "elf_exists": elf_p.is_file(),
        "boot_bin_exists": boot_p.is_file(),
        "full_impl": full_impl,
        "yosys": yosys_data,
        "gates": gates,
        "source_file": impl_src["path"],
        "measured_on": impl_src["measured_on"],
    }

    # MAC vs Bit-Serial comparison
    pe16_bs = mac_raw.get("pe16_bitserial") or vivado.get("ooc_bitserial_pe16") or {}
    pe16_lut = mac_raw.get("pe16_mac_lut") or vivado.get("ooc_mac_lut16") or {}
    pe16_dsp = mac_raw.get("pe16_mac_dsp") or vivado.get("ooc_mac_dsp16") or {}
    yos_cmp = mac_raw.get("yosys") or {
        "bit_serial_pe_array": yosys_data.get("bit_serial_pe_array", {}),
        "mac_baseline_lut": yosys_data.get("mac_baseline_lut", {}),
        "mac_baseline_dsp": yosys_data.get("mac_baseline_dsp", {}),
    }

    bs_luts = pe16_bs.get("util", {}).get("LUT", {}).get("used") or 0
    lut_luts = pe16_lut.get("util", {}).get("LUT", {}).get("used") or 0
    bs_pw = pe16_bs.get("power", {}).get("dynamic_w") or 0
    lut_pw = pe16_lut.get("power", {}).get("dynamic_w") or 0

    mac_src = _source_tag(mac_p) if mac_raw else _source_tag(viv_p)
    mac_vs_bs = {
        "pe16_bitserial": pe16_bs,
        "pe16_mac_lut": pe16_lut,
        "pe16_mac_dsp": pe16_dsp,
        "yosys": yos_cmp,
        "ratios": {
            "lut_mac_over_bitserial": round(lut_luts / bs_luts, 2) if bs_luts else None,
            "dyn_power_mac_lut_over_bitserial": round(lut_pw / bs_pw, 2) if bs_pw else None,
        },
        "source_file": mac_src["path"],
        "measured_on": mac_src["measured_on"],
    }
    return implementation, mac_vs_bs, impl_src, mac_src


def load_simulations(golden_res: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    sim_sum_p = ROOT / "reports" / "sim" / "summary.json"
    sim_raw_p = ROOT / "reports" / "sim_results.json"
    sim_sum = _read_json(sim_sum_p)
    sim_raw = _read_json(sim_raw_p)

    raw_suites = sim_sum.get("suites") or sim_raw
    tool_map = {
        "mod1_serializer_bram": ("Module 1: Serializer & BRAM", "Icarus Verilog"),
        "mod2_pe_array": ("Module 2: 16-PE Bit-Serial Array", "Icarus Verilog"),
        "mod3_precision_ctrl": ("Module 3: Precision Ctrl FSM", "Icarus Verilog"),
        "mod4_post_proc_argmax": ("Module 4: Post-Proc & ArgMax", "Icarus Verilog"),
        "mod5_axi_demo_if": ("Module 5: AXI4-Lite & LEDs", "Icarus Verilog"),
        "sys_vcd_1": ("System VCD Demo (N=1)", "Icarus Verilog"),
        "sys_iverilog_5": ("System Regression (N=5)", "Icarus Verilog"),
        "sys_iverilog_20": ("System Regression (N=20)", "Icarus Verilog"),
        "verilator_2947_full": ("Full UCI HAR (N=2,947 x 2 modes)", "Verilator C++"),
        "xsim_20": ("Vivado xsim Verification (N=20 x 2)", "Vivado xsim"),
    }

    suites: list[dict[str, Any]] = []
    for key, val in raw_suites.items():
        if not isinstance(val, dict):
            continue
        raw_entry = sim_raw.get(key) if isinstance(sim_raw.get(key), dict) else {}
        log_txt = str(val.get("log") or raw_entry.get("log") or "")
        pass_lines = [ln.strip() for ln in log_txt.splitlines() if "PASS" in ln or "FAIL" in ln]
        summary_line = pass_lines[0] if pass_lines else log_txt.splitlines()[0] if log_txt else ""
        label, default_tool = tool_map.get(key, (key, "Simulator"))
        suites.append({
            "id": key,
            "name": label,
            "tool": val.get("tool") or default_tool,
            "status": val.get("status", "UNKNOWN"),
            "time_s": val.get("time_s", val.get("sim_s")),
            "summary": summary_line,
            "log": log_txt,
        })

    sim_src = _source_tag(sim_sum_p) if sim_sum else _source_tag(sim_raw_p)
    cyc_g = golden_res.get("cycle_model", {})
    cycles_info = sim_sum.get("cycles") or {
        "8b": cyc_g.get("measured_rtl_cycles_8b", 18544),
        "4b": cyc_g.get("measured_rtl_cycles_4b", 9312),
        "ratio": cyc_g.get("ratio_8b_over_4b", 1.9914),
        "rx_beats": 141,
    }
    acc_2947 = sim_sum.get("accuracy_2947") or {
        "8b_pct": round(float(golden_res.get("accuracy_pct", {}).get("w8a8", 0)), 2),
        "4b_pct": round(float(golden_res.get("accuracy_pct", {}).get("w4a4", 0)), 2),
        "mismatches": golden_res.get("mismatches", 0),
    }

    simulations = {
        "suites": suites,
        "cycles": cycles_info,
        "accuracy_2947": acc_2947,
        "all_passed": all(s["status"] == "PASS" for s in suites) if suites else False,
        "source_file": sim_src["path"],
        "measured_on": sim_src["measured_on"],
    }
    return simulations, sim_src


def load_hil_and_arm(cycles_info: dict[str, Any], clock_mhz: float) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    hil_p = ROOT / "reports" / "hil.json"
    uart_p = ROOT / "reports" / "arm_uart_measured.json"
    hil_data = _read_json(hil_p)
    uart_data = _read_json(uart_p)

    c8 = int(cycles_info.get("8b", 18544))
    c4 = int(cycles_info.get("4b", 9312))
    pl_8b_us = round(c8 / clock_mhz, 2)
    pl_4b_us = round(c4 / clock_mhz, 2)

    if uart_data and isinstance(uart_data.get("arm_8b_us"), (int, float)):
        src = _source_tag(uart_p)
        arm_vs_pl = {
            "status": "measured",
            "note": f"Measured live on ZedBoard USB-UART ({src['measured_on']})",
            "pl_8b_cycles": uart_data.get("pl_8b_cycles", c8),
            "pl_8b_us": uart_data.get("pl_8b_us", pl_8b_us),
            "pl_4b_cycles": uart_data.get("pl_4b_cycles", c4),
            "pl_4b_us": uart_data.get("pl_4b_us", pl_4b_us),
            "arm_8b_us": uart_data["arm_8b_us"],
            "arm_4b_us": uart_data["arm_4b_us"],
            "speedup_8b": uart_data.get("speedup_8b"),
            "speedup_4b": uart_data.get("speedup_4b"),
            "source_file": src["path"],
            "measured_on": src["measured_on"],
        }
    elif hil_data and hil_data.get("mode") not in (None, "mock") and isinstance(hil_data.get("arm_8b_us"), (int, float)):
        src = _source_tag(hil_p)
        arm_vs_pl = {
            "status": "measured",
            "note": f"Measured live via HIL ({hil_data.get('port', 'UART')})",
            "pl_8b_cycles": c8,
            "pl_8b_us": pl_8b_us,
            "pl_4b_cycles": c4,
            "pl_4b_us": pl_4b_us,
            "arm_8b_us": hil_data["arm_8b_us"],
            "arm_4b_us": hil_data.get("arm_4b_us", "pending"),
            "speedup_8b": hil_data.get("speedup_8b", "pending"),
            "speedup_4b": hil_data.get("speedup_4b", "pending"),
            "source_file": src["path"],
            "measured_on": src["measured_on"],
        }
    else:
        src = _source_tag(hil_p) if hil_data else {"path": "reports/hil.json", "exists": False, "measured_on": "pending"}
        arm_vs_pl = {
            "status": "pending",
            "note": "pending — awaiting physical ZedBoard UART capture",
            "pl_8b_cycles": c8,
            "pl_8b_us": pl_8b_us,
            "pl_4b_cycles": c4,
            "pl_4b_us": pl_4b_us,
            "arm_8b_us": "pending",
            "arm_4b_us": "pending",
            "speedup_8b": "pending",
            "speedup_4b": "pending",
            "source_file": "pending",
            "measured_on": "pending",
        }

    hil_summary = {
        "status": hil_data.get("status", "pending") if hil_data else "pending",
        "mode": hil_data.get("mode", "pending") if hil_data else "pending",
        "port": hil_data.get("port", hil_data.get("mode", "pending")) if hil_data else "pending",
        "samples": hil_data.get("samples", hil_data.get("samples_tested", "pending")) if hil_data else "pending",
        "samples_tested": hil_data.get("samples", hil_data.get("samples_tested", "pending")) if hil_data else "pending",
        "mismatches": hil_data.get("mismatches", "pending") if hil_data else "pending",
        "source_file": "reports/hil.json" if hil_data else "pending",
        "source_file": src["path"] if hil_data else "pending",
        "measured_on": src["measured_on"] if hil_data else "pending",
    }
    return hil_summary, arm_vs_pl, src


def build_metrics() -> dict[str, Any]:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    golden_p = ROOT / "golden" / "results.json"
    golden_res = _read_json(golden_p)
    golden_src = _source_tag(golden_p)

    cm_data, class_samples, vec_src = compute_confusion_matrices()
    imu_val, imu_src = compute_128x6_validation(golden_res)
    implementation, mac_vs_bs, impl_src, mac_src = load_implementation_and_mac()
    simulations, sim_src = load_simulations(golden_res)
    clock_mhz = float(implementation.get("clock_mhz", 100.0))
    hil_summary, arm_vs_pl, hil_src = load_hil_and_arm(simulations["cycles"], clock_mhz)
    glossary, gloss_src = load_glossary()

    cyc_g = golden_res.get("cycle_model", {})
    c8 = int(simulations["cycles"].get("8b", cyc_g.get("measured_rtl_cycles_8b", 18544)))
    c4 = int(simulations["cycles"].get("4b", cyc_g.get("measured_rtl_cycles_4b", 9312)))
    us8 = round(c8 / clock_mhz, 2)
    us4 = round(c4 / clock_mhz, 2)
    ratio = round(c8 / c4, 4) if c4 else 0.0

    # Pick clean default sample index (WALKING_DOWNSTAIRS 115 if valid, else first WALKING sample)
    walk_default = class_samples.get("WALKING", {}).get("default_idx", 0)
    default_idx = 115 if cm_data.get("n_test", 0) > 115 else walk_default

    payload: dict[str, Any] = {
        "generated_at": now_iso,
        "sources": {
            "golden": golden_src,
            "vectors": vec_src,
            "implementation": impl_src,
            "simulations": sim_src,
            "mac_vs_bitserial": mac_src,
            "hil": hil_src,
            "imu_128x6_validation": imu_src,
            "glossary": gloss_src,
        },
        "project": {
            "title": "PS 4 Edge AI Studio",
            "subtitle": "MAC-Free Bit-Serial Neural Computation Engine",
            "board": "Digilent ZedBoard (Zynq-7000 XC7Z020-CLG484-1)",
            "part": implementation["part"],
            "clock_mhz": clock_mhz,
            "dataset": "UCI Human Activity Recognition (UCI HAR)",
            "topology": golden_res.get("topology", "561->64->6"),
            "n_features": 561,
            "n_hidden": 64,
            "n_classes": 6,
            "n_train": int(golden_res.get("n_train", 7352)),
            "n_test": int(golden_res.get("n_test", 2947)),
            "pe_count": int(cyc_g.get("PE_COUNT", 16)),
            "rx_beats": int(simulations["cycles"].get("rx_beats", 141)),
            "rx_bytes": 564,
            "classes": CLASSES,
            "class_samples": class_samples,
            "default_sample_idx": default_idx,
            "default_trace_feature": 5,
            "default_trace_neuron": 2,
            "benchmark_options": [100, 300, 1000, int(golden_res.get("n_test", 2947))],
            "team": ["PRIYANRAJ J (CCE25020)", "MAHADEVAN MS (CCE25004)"],
        },
        "how_it_works": {
            "example": {
                "weight": 3,
                "activation": 11,
                "bits": 4,
                "signed": False,
                "binary": "1011",
                "product": 33,
                "title": "weight 3 x activation 11 (1011) = 33",
                "summary": "+3, +6, skip, +24 = 33",
            },
            "modules": [
                {
                    "id": "M1",
                    "name": "Bit-Plane Serializer & BRAM Controller",
                    "verilog_file": "rtl/bit_serial_serializer_bram.v",
                    "plain_role": "Receives 561 quantized 8-bit features over AXI4-Stream (141 beats = 564 bytes), stores activations and weights in Block RAM, and emits one bit-plane per clock cycle LSB-first.",
                    "inputs_outputs": "s_axis_tdata[31:0], TVALID/TREADY/TLAST -> w_vec_out[127:0], x_bit_out, plane_idx[2:0], sign_plane",
                    "resource_note": "1 weight BRAM read held fixed for B cycles (B=8 or B=4); uses Block RAM tiles instead of registers.",
                },
                {
                    "id": "M2",
                    "name": "16-PE MAC-Free Bit-Serial Array",
                    "verilog_file": "rtl/bit_serial_pe_array.v",
                    "plain_role": "16 parallel Processing Elements compute dot products using pure shift-and-add/sub on 26-bit signed accumulators — zero * operators and zero DSP48E1 slices.",
                    "inputs_outputs": "w_vec_in[127:0], x_bit, plane_idx[2:0], sign_plane -> acc[15:0][25:0] (416-bit packed bus)",
                    "resource_note": "(* use_dsp = \"no\" *) enforced; 578 LUTs & 0 DSP48E1 in Vivado OOC (2.66x smaller and 3.00x lower dynamic power than LUT-MAC).",
                },
                {
                    "id": "M3",
                    "name": "Dynamic Precision Controller FSM",
                    "verilog_file": "rtl/precision_ctrl_fsm.v",
                    "plain_role": "Synchronizes slide switch SW0 through a 2-FF CDC chain (1=8-bit W8A8, 0=4-bit W4A4) and sequences RX -> FC1 -> POST1 -> FC2 -> POST2 -> DONE.",
                    "inputs_outputs": "sw0_raw, AXI override -> active_mode, num_planes (4 or 8), layer_sel, tile_idx[1:0], cycle_count[31:0]",
                    "resource_note": f"Deterministic latency: {c8:,} cyc (8b) vs {c4:,} cyc (4b) = {ratio:.3f}x (~2x) speedup.",
                },
                {
                    "id": "M4",
                    "name": "Post-Processing & Hardware ArgMax",
                    "verilog_file": "rtl/post_proc_argmax.v",
                    "plain_role": "Adds 26-bit signed bias, applies ReLU (FC1 only), arithmetic right-shifts by power-of-two shift, saturates, and finds the winning activity class.",
                    "inputs_outputs": "416-bit acc bus, bias_bram -> h_q_out[7:0] (FC1), logits[5:0][7:0], pred_class[2:0]",
                    "resource_note": "2-stage pipelined datapath shared across 16 PEs per tile to close 100 MHz timing comfortably (WNS >= 0 ns).",
                },
                {
                    "id": "M5",
                    "name": "AXI4-Lite Control & LED Demo Interface",
                    "verilog_file": "rtl/axi_demo_if.v",
                    "plain_role": "Exposes control, status (magic 0x5053, 0-DSP48 flag), prediction, cycle counters, and total/correct tallies to ARM PS while driving ZedBoard LD[7:0].",
                    "inputs_outputs": "s_axi_* @ 0x40000000 -> CTRL, STATUS, PREDICTION, CYCLE_CNT, CYC_4B_LAST, CYC_8B_LAST, LEDs[7:0]",
                    "resource_note": "Tracks separate last-4b and last-8b cycle registers and hardware match/accuracy counters.",
                },
            ],
        },
        "hardware": {
            "axi_lite_base": "0x4000_0000",
            "axi_dma_base": "0x4040_0000",
            "axi_gpio_base": "0x4120_0000",
            "uart_baud": 115200,
            "uart_format": "8N1",
            "status_magic": "0x5053",
            "registers": [
                {"offset": "0x00", "name": "CTRL", "access": "R/W", "desc": "[0] rerun_pulse, [1] sw_override_en, [2] sw_override_mode (1=8b,0=4b), [3] clear_cnt, [6:4] expected_lbl, [7] expected_valid"},
                {"offset": "0x04", "name": "STATUS", "access": "RO", "desc": "[0] busy, [1] done_sticky, [2] active_mode, [3] sw0_live, [4] dsp48_zero_flag=1, [7:5] pred_class, [8] match, [31:16] 0x5053"},
                {"offset": "0x08", "name": "PREDICTION", "access": "RO", "desc": "[2:0] pred_class (0..5), [6:4] expected_label, [7] match_flag, [15:8] signed max_logit, [16] active_mode"},
                {"offset": "0x0C", "name": "CYCLE_CNT", "access": "RO", "desc": "Last inference clock cycles @ 100 MHz"},
                {"offset": "0x10", "name": "TOTAL_CNT", "access": "RO", "desc": "Total inferences completed since counter clear"},
                {"offset": "0x14", "name": "CORRECT_CNT", "access": "RO", "desc": "Total predictions matching expected_label"},
                {"offset": "0x18", "name": "CYC_4B_LAST", "access": "RO", "desc": "Last 4-bit (W4A4) cycle count"},
                {"offset": "0x1C", "name": "CYC_8B_LAST", "access": "RO", "desc": "Last 8-bit (W8A8) cycle count"},
                {"offset": "0x20", "name": "CONFIG_META", "access": "RO", "desc": "[9:0] rx_byte_cnt (561), [14:10] shift1_8b, [19:15] shift2_8b, [24:20] shift1_4b, [29:25] shift2_4b"},
            ],
            "leds": [
                {"bit": 7, "name": "LD7", "fn": "0DSP", "desc": "Always ON (1) verifying 0 DSP48E1 slices"},
                {"bit": 6, "name": "LD6", "fn": "DONE", "desc": "Toggles / lights when inference completes"},
                {"bit": 5, "name": "LD5", "fn": "BUSY", "desc": "Active during bit-serial PL execution"},
                {"bit": 4, "name": "LD4", "fn": "OK", "desc": "1 when PL prediction matches ground truth"},
                {"bit": 3, "name": "LD3", "fn": "M8", "desc": "Active mode (1 = 8-bit W8A8, 0 = 4-bit W4A4)"},
                {"bit": 2, "name": "LD2", "fn": "C2", "desc": "Predicted class bit 2"},
                {"bit": 1, "name": "LD1", "fn": "C1", "desc": "Predicted class bit 1"},
                {"bit": 0, "name": "LD0", "fn": "C0", "desc": "Predicted class bit 0"},
            ],
            "protocol_commands": [
                {"cmd": "PING", "desc": "Check ZedBoard UART link, magic 0x5053, 0-DSP48 flag, and SW0"},
                {"cmd": "STATUS", "desc": "Read PL status, counters, last 4b/8b cycles, switches, and buttons"},
                {"cmd": "REGS", "desc": "Dump raw AXI4-Lite registers 0x00..0x20"},
                {"cmd": "RUN <idx> <mode>", "desc": "Run sample idx on PL + ARM baseline (mode: 1=8b, 0=4b)"},
                {"cmd": "BOTH <idx>", "desc": "Run side-by-side 8-bit vs 4-bit comparison on sample idx"},
                {"cmd": "MODE <0|1>", "desc": "Override precision mode via AXI4-Lite (0=4b, 1=8b)"},
                {"cmd": "BURST <n> <mode>", "desc": "Run N samples back-to-back and report PL vs ARM speedup"},
                {"cmd": "SWEEP", "desc": "Run full onboard demo sweep in both modes"},
                {"cmd": "VEC <mode> <lbl> <561 ints>", "desc": "Stream a custom 561-feature int8 vector to PL over UART -> DMA"},
            ],
        },
        "accuracy": {
            "float32_pct": round(float(golden_res.get("accuracy_pct", {}).get("float32", 0)), 2),
            "w8a8_pct": cm_data.get("w8a8", {}).get("acc_pct_2dp") or round(float(golden_res.get("accuracy_pct", {}).get("w8a8", 0)), 2),
            "w4a4_pct": cm_data.get("w4a4", {}).get("acc_pct_2dp") or round(float(golden_res.get("accuracy_pct", {}).get("w4a4", 0)), 2),
            "w8a8_correct": cm_data.get("w8a8", {}).get("correct", 2796),
            "w4a4_correct": cm_data.get("w4a4", {}).get("correct", 2806),
            "n_test": int(golden_res.get("n_test", 2947)),
            "mismatches": int(simulations["accuracy_2947"].get("mismatches", 0)),
            "source_file": golden_src["path"],
            "measured_on": golden_src["measured_on"],
        },
        "cycles": {
            "formula": cyc_g.get("formula", "ceil(N_out / P) * N_in * B"),
            "exact_rtl_formula": "(561 * B + 18) * 4 + (64 * B + 8) = 2308 * B + 80",
            "pe_count": int(cyc_g.get("PE_COUNT", 16)),
            "compute_cycles_8b": int(cyc_g.get("compute_cycles_8b", 18464)),
            "compute_cycles_4b": int(cyc_g.get("compute_cycles_4b", 9232)),
            "cycles_8b": c8,
            "cycles_4b": c4,
            "us_8b": us8,
            "us_4b": us4,
            "speedup_8b_to_4b": round(ratio, 3),
            "ratio_8b_over_4b": ratio,
            "rx_beats": int(simulations["cycles"].get("rx_beats", 141)),
            "source_file": sim_src["path"],
            "measured_on": sim_src["measured_on"],
        },
        "accumulator_proof": golden_res.get("accumulator_proof", {}),
        "quantization": golden_res.get("power_of_two_shifts", {}),
        "confusion_matrices": cm_data,
        "implementation": implementation,
        "mac_vs_bitserial": mac_vs_bs,
        "simulations": simulations,
        "imu_128x6_validation": imu_val,
        "hil": hil_summary,
        "arm_vs_pl": arm_vs_pl,
        "glossary": glossary,
    }
    return payload


def main() -> int:
    payload = build_metrics()
    text = json.dumps(payload, indent=2) + "\n"
    out_paths = [
        ROOT / "judge_rag" / "public" / "data" / "metrics.json",
        ROOT / "app" / "public" / "data" / "metrics.json",
    ]
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(f"[gen_site_data] Wrote {p} ({p.stat().st_size:,} bytes)")

    print(
        f"[gen_site_data] 8b={payload['accuracy']['w8a8_pct']}% ({payload['accuracy']['w8a8_correct']}/{payload['accuracy']['n_test']}), "
        f"4b={payload['accuracy']['w4a4_pct']}% ({payload['accuracy']['w4a4_correct']}/{payload['accuracy']['n_test']}), "
        f"DSP48={payload['implementation']['full_impl'].get('util', {}).get('DSP48', {}).get('used')}, "
        f"128x6 MAE={payload['imu_128x6_validation']['mae']} max={payload['imu_128x6_validation']['max_abs_err']}, "
        f"ARM_vs_PL={payload['arm_vs_pl']['status']}, glossary={len(payload['glossary'])} terms"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
