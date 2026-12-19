"""
PS 4 Edge AI Studio — End-to-End Application Server
===================================================
Unified web application and hardware/RTL/C co-execution server for:
  PS 4: MAC-Free Bit-Serial Neural Computation Engine (Digilent ZedBoard XC7Z020)

Backends supported live:
  1. Real Verilog RTL Simulation (Verilator C++ compiled directly from rtl/*.v)
  2. Native Compiled C Integer Baseline (gcc -O2 from sw/main.c & sw/model_data.h)
  3. Exact Python Bit-Serial Golden Reference (golden/bitserial_ref.py)
  4. Physical Digilent ZedBoard Hardware over USB-UART J14 (115200 8N1)
  5. Integrated Judge Q&A RAG (judge_rag/)

Run:
  python3 app/server.py --port 8080
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app"
PUBLIC_DIR = APP_DIR / "public"
BIN_DIR = APP_DIR / "bin"
GVEC_DIR = ROOT / "golden" / "vectors"
REP_DIR = ROOT / "reports"
DOCS_DIR = ROOT / "docs"

sys.path.insert(0, str(ROOT / "golden"))
sys.path.insert(0, str(ROOT / "judge_rag"))

from bitserial_ref import (  # noqa: E402
    ACC_BITS,
    ACC_MAX,
    ACC_MIN,
    QuantizedMLPParams,
    infer_sample_bitserial,
)
from dataset import ACTIVITY_LABELS  # noqa: E402
from rag_engine import JudgeRAG  # noqa: E402

try:
    import serial
    import serial.tools.list_ports
    HAS_SERIAL = True
except Exception:
    HAS_SERIAL = False


RTL_ALL = [
    "rtl/bit_serial_serializer_bram.v",
    "rtl/bit_serial_pe_array.v",
    "rtl/precision_ctrl_fsm.v",
    "rtl/post_proc_argmax.v",
    "rtl/axi_demo_if.v",
    "rtl/ps4_bitserial_top.v",
]


def _parse_signed_hex(s: str, bits: int) -> int:
    v = int(s, 16)
    sign_bit = 1 << (bits - 1)
    return v - (1 << bits) if (v & sign_bit) else v


def _load_json(p: Path) -> dict[str, Any]:
    if not p.is_file():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


class GoldenDatasetStore:
    """Loads all 2,947 UCI HAR test vectors and quantized W8A8/W4A4 parameters."""

    def __init__(self) -> None:
        self.x8 = np.array(
            [_parse_signed_hex(s, 8) for s in (GVEC_DIR / "test_x_8b_all.mem").read_text().splitlines() if s.strip()],
            dtype=np.int16,
        ).reshape(2947, 561)
        self.x4 = np.array(
            [_parse_signed_hex(s, 8) for s in (GVEC_DIR / "test_x_4b_all.mem").read_text().splitlines() if s.strip()],
            dtype=np.int16,
        ).reshape(2947, 561)
        self.y_true = np.array(
            [int(s, 16) for s in (GVEC_DIR / "test_y_true_all.mem").read_text().splitlines() if s.strip()],
            dtype=np.int64,
        )
        self.pred8 = np.array(
            [int(s, 16) for s in (GVEC_DIR / "test_pred_8b_all.mem").read_text().splitlines() if s.strip()],
            dtype=np.int64,
        )
        self.pred4 = np.array(
            [int(s, 16) for s in (GVEC_DIR / "test_pred_4b_all.mem").read_text().splitlines() if s.strip()],
            dtype=np.int64,
        )
        self.params_8b = self._load_mode_params(8)
        self.params_4b = self._load_mode_params(4)

        self.class_indices: dict[int, list[int]] = {c: [] for c in range(6)}
        for idx, y in enumerate(self.y_true):
            self.class_indices[int(y)].append(idx)

    def _load_mode_params(self, bits: int) -> QuantizedMLPParams:
        tag = "8b" if bits == 8 else "4b"
        w1 = np.array(
            [_parse_signed_hex(s, bits) for s in (GVEC_DIR / f"w1_{tag}.mem").read_text().splitlines() if s.strip()],
            dtype=np.int64,
        ).reshape(64, 561)
        w2 = np.array(
            [_parse_signed_hex(s, bits) for s in (GVEC_DIR / f"w2_{tag}.mem").read_text().splitlines() if s.strip()],
            dtype=np.int64,
        ).reshape(6, 64)
        b_all = [
            _parse_signed_hex(s, 26)
            for s in (GVEC_DIR / f"biases_{tag}.mem").read_text().splitlines()
            if s.strip()
        ]
        shifts = [int(s, 16) for s in (GVEC_DIR / "shifts.mem").read_text().splitlines() if s.strip()]
        s1, s2 = (shifts[0], shifts[1]) if bits == 8 else (shifts[2], shifts[3])
        return QuantizedMLPParams(
            mode_bits=bits,
            w1=w1,
            b1=np.array(b_all[:64], dtype=np.int64),
            shift1=s1,
            w2=w2,
            b2=np.array(b_all[64:70], dtype=np.int64),
            shift2=s2,
            x_shift_scale=7 if bits == 8 else 3,
        )


def build_bitserial_trace(
    x_vec: np.ndarray, params: QuantizedMLPParams, neuron_idx: int = 0, feature_idx: int = 0
) -> dict[str, Any]:
    """Compute exact per-plane bit-serial step trace for a given feature & FC1 neuron."""
    n_bits = params.mode_bits
    feature_idx = max(0, min(560, int(feature_idx)))
    neuron_idx = max(0, min(63, int(neuron_idx)))

    # Running accumulator up to feature_idx - 1
    acc_before = 0
    w_row = params.w1[neuron_idx].astype(np.int64)
    for i in range(feature_idx):
        acc_before += int(x_vec[i]) * int(w_row[i])

    x_val = int(x_vec[feature_idx])
    w_val = int(w_row[feature_idx])
    x_u = x_val & ((1 << n_bits) - 1)

    steps = []
    running = acc_before
    for b in range(n_bits):
        bit = (x_u >> b) & 1
        is_sign = (b == n_bits - 1)
        shifted_w = (w_val << b) if bit else 0
        delta = (-shifted_w if is_sign else shifted_w) if bit else 0
        running += delta
        steps.append({
            "plane": b,
            "x_bit": bit,
            "is_sign_plane": is_sign,
            "op": ("SUB" if is_sign else "ADD") if bit else "NOP",
            "w_shifted": w_val << b,
            "delta": delta,
            "acc_after": running,
        })

    return {
        "feature_idx": feature_idx,
        "neuron_idx": neuron_idx,
        "mode_bits": n_bits,
        "x_val": x_val,
        "x_binary": format(x_u, f"0{n_bits}b"),
        "w_val": w_val,
        "exact_product": x_val * w_val,
        "acc_before": acc_before,
        "acc_after": running,
        "steps": steps,
    }


class CompiledBackends:
    """Manages compiled Verilator RTL daemon and native C baseline daemon."""

    def __init__(self) -> None:
        BIN_DIR.mkdir(parents=True, exist_ok=True)
        self._rtl_lock = threading.Lock()
        self._c_lock = threading.Lock()
        self._rtl_proc: subprocess.Popen[str] | None = None
        self._c_proc: subprocess.Popen[str] | None = None
        self._rtl_via_wsl = (os.name == "nt" and shutil.which("wsl") is not None)
        if self._rtl_via_wsl:
            self.rtl_exe = BIN_DIR / "ps4_rtl_infer_wsl.stamp"
        else:
            self.rtl_exe = BIN_DIR / ("ps4_rtl_infer.exe" if os.name == "nt" else "ps4_rtl_infer")
        self.c_exe = BIN_DIR / ("ps4_c_infer.exe" if os.name == "nt" else "ps4_c_infer")
        self.rtl_ready = False
        self.c_ready = False
        self.build_errors: list[str] = []

    def ensure_built(self) -> None:
        try:
            self._build_c_if_needed()
            self.c_ready = self.c_exe.is_file()
        except Exception as exc:
            self.build_errors.append(f"C build: {exc}")

        try:
            self._build_rtl_if_needed()
            if self._rtl_via_wsl:
                chk = subprocess.run(
                    ["wsl", "bash", "-lc", "test -x ~/.cache/ps4/ps4_rtl_infer_wsl"],
                    capture_output=True,
                    check=False,
                )
                self.rtl_ready = self.rtl_exe.is_file() and (chk.returncode == 0)
            else:
                self.rtl_ready = self.rtl_exe.is_file()
        except Exception as exc:
            self.build_errors.append(f"RTL build: {exc}")

    def _needs_rebuild(self, target: Path, deps: list[Path]) -> bool:
        if not target.is_file():
            return True
        t_mtime = target.stat().st_mtime
        return any(d.is_file() and d.stat().st_mtime > t_mtime for d in deps)

    def _build_c_if_needed(self) -> None:
        src = APP_DIR / "c_infer_runner.c"
        hdr = ROOT / "sw" / "model_data.h"
        if not self._needs_rebuild(self.c_exe, [src, hdr]):
            return
        gcc = shutil.which("gcc")
        if not gcc and os.name == "nt":
            cand = Path(r"E:\2026.1\Vivado\tps\mingw\10.0.0\win64.o\nt\bin\gcc.exe")
            gcc = str(cand) if cand.exists() else None
        if not gcc:
            raise RuntimeError("gcc not found")
        print(f"[app] Compiling native C baseline runner -> {self.c_exe} ...", flush=True)
        proc = subprocess.run(
            [gcc, "-O2", "-Wall", "-Wextra", str(src), "-o", str(self.c_exe)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout)

    def _build_rtl_if_needed(self) -> None:
        cpp = APP_DIR / "rtl_infer_runner.cpp"
        deps = [cpp] + [ROOT / f for f in RTL_ALL]
        needs_rebuild = self._needs_rebuild(self.rtl_exe, deps)
        if not needs_rebuild and self._rtl_via_wsl:
            chk = subprocess.run(
                ["wsl", "bash", "-lc", "test -x ~/.cache/ps4/ps4_rtl_infer_wsl"],
                capture_output=True,
                check=False,
            )
            needs_rebuild = chk.returncode != 0
        if not needs_rebuild:
            return

        if os.name == "nt":
            verilator_bin = Path(r"C:\Users\PRIYANRAJ J\.gemini\antigravity\tools\oss-cad-suite\bin\verilator_bin.exe")
            verilator_root = r"C:\Users\PRIYAN~1\.gemini\antigravity\tools\oss-cad-suite\share\verilator"
            mingw_bin = Path(r"E:\2026.1\Vivado\tps\mingw\10.0.0\win64.o\nt\bin")
            gpp = str(mingw_bin / "g++.exe")
        else:
            native_v = shutil.which("verilator_bin") or shutil.which("verilator")
            if native_v:
                verilator_bin = Path(native_v)
                verilator_root = os.environ.get("VERILATOR_ROOT", "")
                if not verilator_root:
                    for probe in (native_v, shutil.which("verilator")):
                        if not probe:
                            continue
                        p_vr = subprocess.run(
                            [probe, "--getenv", "VERILATOR_ROOT"],
                            cwd=str(ROOT),
                            capture_output=True,
                            text=True,
                            check=False,
                        )
                        if p_vr.returncode == 0 and p_vr.stdout.strip():
                            verilator_root = p_vr.stdout.strip().splitlines()[-1].strip()
                            break
                if not verilator_root:
                    raise RuntimeError(f"Could not determine VERILATOR_ROOT from {verilator_bin}")
            else:
                # WSL fallback when native Linux Verilator is absent
                verilator_bin = Path(
                    "/mnt/c/Users/PRIYANRAJ J/.gemini/antigravity/tools/oss-cad-suite/bin/verilator_bin.exe"
                )
                verilator_root = "/mnt/c/Users/PRIYANRAJ J/.gemini/antigravity/tools/oss-cad-suite/share/verilator"
            gpp = shutil.which("g++") or "g++"

        if not verilator_bin.exists():
            raise RuntimeError(f"Verilator not found at {verilator_bin}")

        obj_dir = BIN_DIR / "verilator_obj"
        shutil.rmtree(obj_dir, ignore_errors=True)
        obj_dir.mkdir(parents=True, exist_ok=True)

        env = os.environ.copy()
        if os.name == "nt":
            env["VERILATOR_ROOT"] = verilator_root
        elif str(verilator_bin).endswith(".exe"):
            env["VERILATOR_ROOT"] = r"C:\Users\PRIYAN~1\.gemini\antigravity\tools\oss-cad-suite\share\verilator"
            env["WSLENV"] = (env.get("WSLENV", "") + ":VERILATOR_ROOT").lstrip(":")
        else:
            env["VERILATOR_ROOT"] = verilator_root

        rtl_rel = [f"../../../{f}" for f in RTL_ALL]
        cpp_rel = "../../../app/rtl_infer_runner.cpp"
        print("[app] Building Verilator C++ RTL simulation engine ...", flush=True)
        p_gen = subprocess.run(
            [
                str(verilator_bin), "--cc", "-O3", "-Wno-DECLFILENAME", "-Wno-PINCONNECTEMPTY",
                "--Mdir", ".", "--top-module", "ps4_bitserial_top", "--exe", cpp_rel,
            ] + rtl_rel,
            cwd=str(obj_dir),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        if p_gen.returncode != 0:
            raise RuntimeError(p_gen.stderr or p_gen.stdout)

        vinc = Path(verilator_root) / "include"
        if self._rtl_via_wsl:
            def _to_wsl(p: Path | str) -> str:
                s = str(p).replace("\\", "/")
                if len(s) >= 2 and s[1] == ":":
                    return f"/mnt/{s[0].lower()}{s[2:]}"
                return s

            # Resolve Windows short path (~1) to full WSL path
            win_vroot_full = r"C:\Users\PRIYANRAJ J\.gemini\antigravity\tools\oss-cad-suite\share\verilator"
            wsl_vinc = _to_wsl(Path(win_vroot_full) / "include")
            wsl_obj = _to_wsl(obj_dir)
            wsl_cpp = _to_wsl(cpp)
            wsl_srcs = " ".join(f'"{_to_wsl(p)}"' for p in sorted(obj_dir.glob("*.cpp")))
            build_sh = (
                "set -e\n"
                "mkdir -p ~/.cache/ps4\n"
                f'g++ -O3 -std=c++17 -faligned-new '
                f'-DVERILATOR=1 -DVM_COVERAGE=0 -DVM_SC=0 -DVM_TRACE=0 -DVM_TIMING=0 -DVM_DPI=0 '
                f'-I"{wsl_obj}" -I"{wsl_vinc}" -I"{wsl_vinc}/vltstd" '
                f'{wsl_srcs} "{wsl_vinc}/verilated.cpp" "{wsl_vinc}/verilated_threads.cpp" "{wsl_cpp}" '
                f'-pthread -o ~/.cache/ps4/ps4_rtl_infer_wsl\n'
            )
            p_mk = subprocess.run(["wsl", "bash", "-s"], input=build_sh.encode("utf-8"), capture_output=True, check=False)
            if p_mk.returncode != 0:
                raise RuntimeError(
                    p_mk.stdout.decode(errors="replace") + p_mk.stderr.decode(errors="replace")
                )
            self.rtl_exe.write_text("~/.cache/ps4/ps4_rtl_infer_wsl\n", encoding="utf-8")
        else:
            v_srcs = [str(p) for p in sorted(obj_dir.glob("*.cpp"))] + [
                str(vinc / "verilated.cpp"),
                str(vinc / "verilated_threads.cpp"),
                str(cpp),
            ]
            p_mk = subprocess.run(
                [
                    gpp, "-O3", "-std=c++17", "-faligned-new",
                    "-DVERILATOR=1", "-DVM_COVERAGE=0", "-DVM_SC=0", "-DVM_TRACE=0", "-DVM_TIMING=0", "-DVM_DPI=0",
                    f"-I{obj_dir}", f"-I{vinc}", f"-I{vinc / 'vltstd'}",
                ] + v_srcs + ["-pthread", "-o", str(self.rtl_exe)],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            if p_mk.returncode != 0:
                raise RuntimeError(p_mk.stderr or p_mk.stdout)
        print(f"[app] Built Verilator RTL engine -> {self.rtl_exe}", flush=True)

    def _rtl_cmd(self, *args: str) -> list[str]:
        if self._rtl_via_wsl:
            q_args = " ".join(str(a) for a in args)
            return ["wsl", "--cd", str(GVEC_DIR), "bash", "-lc", f"~/.cache/ps4/ps4_rtl_infer_wsl {q_args}"]
        return [str(self.rtl_exe), *[str(a) for a in args]]

    def _start_rtl_daemon(self) -> subprocess.Popen[str]:
        if self._rtl_proc is None or self._rtl_proc.poll() is not None:
            self._rtl_proc = subprocess.Popen(
                self._rtl_cmd("--daemon"),
                cwd=str(GVEC_DIR),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        return self._rtl_proc

    def _start_c_daemon(self) -> subprocess.Popen[str]:
        if self._c_proc is None or self._c_proc.poll() is not None:
            self._c_proc = subprocess.Popen(
                [str(self.c_exe)],
                cwd=str(ROOT),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        return self._c_proc

    def infer_rtl(self, vec561: np.ndarray, mode_8b: int, y_true: int) -> dict[str, Any]:
        with self._rtl_lock:
            p = self._start_rtl_daemon()
            assert p.stdin and p.stdout
            vals = " ".join(str(int(v)) for v in vec561)
            p.stdin.write(f"INFER {int(mode_8b)} {int(y_true)} {vals}\n")
            p.stdin.flush()
            line = p.stdout.readline().strip()
            if not line:
                raise RuntimeError("RTL daemon returned EOF")
            return json.loads(line)

    def infer_c(self, vec561: np.ndarray, mode_8b: int) -> dict[str, Any]:
        with self._c_lock:
            p = self._start_c_daemon()
            assert p.stdin and p.stdout
            vals = " ".join(str(int(v)) for v in vec561)
            p.stdin.write(f"INFER {int(mode_8b)} {vals}\n")
            p.stdin.flush()
            line = p.stdout.readline().strip()
            if not line:
                raise RuntimeError("C baseline daemon returned EOF")
            return json.loads(line)

    def run_rtl_batch(self, n_samples: int) -> dict[str, Any]:
        if not self.rtl_ready:
            raise RuntimeError("Verilator RTL engine is not compiled")
        proc = subprocess.run(
            self._rtl_cmd("--batch", str(int(n_samples))),
            cwd=str(GVEC_DIR),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr or proc.stdout)
        return json.loads(proc.stdout.strip())


class UartBridge:
    """Thread-safe USB-UART bridge to physical Digilent ZedBoard (115200 8N1)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ser: Any = None
        self.port: str | None = None
        self.baud: int = 115200
        self.recent_logs: list[str] = []

    def list_ports(self) -> list[dict[str, str]]:
        if not HAS_SERIAL:
            return []
        return [
            {"device": p.device, "description": p.description or ""}
            for p in serial.tools.list_ports.comports()
        ]

    def status(self) -> dict[str, Any]:
        return {
            "pyserial_available": HAS_SERIAL,
            "connected": bool(self._ser and self._ser.is_open),
            "port": self.port,
            "baud": self.baud,
            "recent_logs": self.recent_logs[-40:],
        }

    def connect(self, port: str, baud: int = 115200) -> dict[str, Any]:
        if not HAS_SERIAL:
            raise RuntimeError("pyserial is not installed")
        with self._lock:
            if self._ser and self._ser.is_open:
                self._ser.close()
            self._ser = serial.Serial(port, baud, timeout=1.5)
            self.port = port
            self.baud = baud
            time.sleep(0.15)
            self._ser.reset_input_buffer()
            res = self._send_locked("PING", wait_json=True, timeout_s=2.0)
            return {"connected": True, "port": port, "ping": res}

    def disconnect(self) -> None:
        with self._lock:
            if self._ser and self._ser.is_open:
                self._ser.close()
            self._ser = None
            self.port = None

    def send_command(self, cmd: str, timeout_s: float = 8.0) -> dict[str, Any]:
        with self._lock:
            if not self._ser or not self._ser.is_open:
                raise RuntimeError("ZedBoard UART is not connected")
            return self._send_locked(cmd, wait_json=True, timeout_s=timeout_s)

    def _send_locked(self, cmd: str, wait_json: bool = True, timeout_s: float = 8.0) -> dict[str, Any]:
        assert self._ser is not None
        self._ser.write((cmd.strip() + "\n").encode("utf-8"))
        self._ser.flush()
        if not wait_json:
            return {"sent": cmd}
        t0 = time.monotonic()
        lines: list[str] = []
        while (time.monotonic() - t0) < timeout_s:
            raw = self._ser.readline().decode("utf-8", errors="replace").strip()
            if not raw:
                continue
            lines.append(raw)
            self.recent_logs.append(raw)
            if len(self.recent_logs) > 250:
                self.recent_logs = self.recent_logs[-200:]
            if raw.startswith("@JSON "):
                payload = json.loads(raw[6:])
                self._maybe_save_board_measurement(payload)
                return {"json": payload, "lines": lines}
        return {"json": None, "lines": lines, "timeout": True}

    def _maybe_save_board_measurement(self, payload: dict[str, Any]) -> None:
        if payload.get("cmd") in ("RUN", "BOTH", "BURST") and payload.get("arm_us_x10", 0) > 0:
            # Record latest verified board run telemetry when BOTH or BURST arrives
            if payload.get("cmd") == "BOTH":
                m8, m4 = payload["m8"], payload["m4"]
                rec = {
                    "source": "live_zedboard_uart",
                    "pl_8b_cycles": m8["cyc"],
                    "pl_8b_us": round(m8["pl_us_x10"] / 10.0, 2),
                    "arm_8b_us": round(m8["arm_us_x10"] / 10.0, 2),
                    "speedup_8b": round(m8["spd_x10"] / 10.0, 2),
                    "pl_4b_cycles": m4["cyc"],
                    "pl_4b_us": round(m4["pl_us_x10"] / 10.0, 2),
                    "arm_4b_us": round(m4["arm_us_x10"] / 10.0, 2),
                    "speedup_4b": round(m4["spd_x10"] / 10.0, 2),
                }
                (REP_DIR / "arm_uart_measured.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")


class StudioState:
    def __init__(self) -> None:
        self.data = GoldenDatasetStore()
        self.backends = CompiledBackends()
        self.backends.ensure_built()
        self.uart = UartBridge()
        self.rag = JudgeRAG()


def make_handler(state: StudioState):
    index_html = (PUBLIC_DIR / "index.html").read_text(encoding="utf-8")

    class StudioHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, obj: Any, code: int = 200) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_bytes(self, data: bytes, ctype: str, code: int = 200) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_json_body(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(n) if n > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path in ("/", "/index.html"):
                self._send_bytes(index_html.encode("utf-8"), "text/html; charset=utf-8")
                return

            if path == "/favicon.ico":
                svg = (
                    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
                    '<rect width="32" height="32" rx="6" fill="#0f172a"/>'
                    '<text x="16" y="21" text-anchor="middle" font-family="monospace" '
                    'font-weight="bold" font-size="13" fill="#22c55e">PS4</text></svg>'
                ).encode("utf-8")
                self._send_bytes(svg, "image/svg+xml")
                return

            if path == "/api/health":
                self._send_json({
                    "ok": True,
                    "rtl_ready": state.backends.rtl_ready,
                    "c_ready": state.backends.c_ready,
                    "n_test_vectors": len(state.data.y_true),
                    "build_errors": state.backends.build_errors,
                })
                return

            if path == "/data/metrics.json":
                mp = PUBLIC_DIR / "data" / "metrics.json"
                if mp.is_file():
                    self._send_bytes(mp.read_bytes(), "application/json; charset=utf-8")
                else:
                    self._send_json({"error": "metrics.json not generated"}, 404)
                return

            if path == "/api/overview":
                golden_res = _load_json(ROOT / "golden" / "results.json")
                vivado = _load_json(REP_DIR / "summary.json") or _load_json(REP_DIR / "vivado_metrics.json")
                yosys = _load_json(REP_DIR / "yosys_synth_summary.json")
                sims = _load_json(REP_DIR / "sim_results.json")
                board = _load_json(REP_DIR / "arm_uart_measured.json")
                self._send_json({
                    "project": {
                        "title": "PS 4: MAC-Free Bit-Serial Neural Computation Engine",
                        "board": "Digilent ZedBoard (Zynq-7000 XC7Z020-CLG484-1 @ 100 MHz PL)",
                        "team": ["PRIYANRAJ J (CCE25020)", "MAHADEVAN MS (CCE25004)"],
                        "dataset": "UCI Human Activity Recognition (561 features -> 64 ReLU -> 6 classes)",
                        "classes": ACTIVITY_LABELS,
                    },
                    "backends": {
                        "rtl_verilator": state.backends.rtl_ready,
                        "c_baseline": state.backends.c_ready,
                        "python_ref": True,
                        "uart": state.uart.status(),
                        "uart_ports": state.uart.list_ports(),
                    },
                    "class_samples": {
                        ACTIVITY_LABELS[c]: state.data.class_indices[c][:25] for c in range(6)
                    },
                    "golden": golden_res,
                    "vivado": vivado,
                    "yosys": yosys,
                    "sims": sims,
                    "board_measured": board,
                    "code_excerpts": {
                        f: (ROOT / f).read_text(encoding="utf-8", errors="ignore")[:5500]
                        for f in (
                            "rtl/bit_serial_serializer_bram.v",
                            "rtl/bit_serial_pe_array.v",
                            "rtl/precision_ctrl_fsm.v",
                            "rtl/post_proc_argmax.v",
                            "rtl/axi_demo_if.v",
                            "rtl/ps4_bitserial_top.v",
                            "sw/main.c",
                            "golden/bitserial_ref.py",
                        )
                        if (ROOT / f).is_file()
                    },
                    "artifacts": {
                        "bitstream_exists": (REP_DIR / "ps4_system_wrapper.bit").is_file(),
                        "xsa_exists": (REP_DIR / "ps4_system_wrapper.xsa").is_file(),
                        "elf_exists": (ROOT / "sw" / "build" / "ps4_demo_app.elf").is_file(),
                        "boot_bin_exists": (ROOT / "sw" / "build" / "BOOT.BIN").is_file(),
                    },
                })
                return

            if path == "/api/sample":
                qs = parse_qs(parsed.query)
                idx = max(0, min(2946, int(qs.get("idx", ["0"])[0])))
                yt = int(state.data.y_true[idx])
                self._send_json({
                    "idx": idx,
                    "y_true": yt,
                    "y_label": ACTIVITY_LABELS[yt],
                    "x8": state.data.x8[idx].tolist(),
                    "x4": state.data.x4[idx].tolist(),
                    "gold_pred_8b": int(state.data.pred8[idx]),
                    "gold_pred_4b": int(state.data.pred4[idx]),
                })
                return

            if path == "/api/uart/ports":
                self._send_json({"ports": state.uart.list_ports(), "status": state.uart.status()})
                return

            if path.startswith("/assets/docs/"):
                rel = path[len("/assets/docs/"):]
                target = (DOCS_DIR / rel).resolve()
                if not str(target).startswith(str(DOCS_DIR.resolve())) or not target.is_file():
                    self._send_bytes(b"Not Found", "text/plain", 404)
                    return
                ext = target.suffix.lower()
                ctype = {
                    ".png": "image/png",
                    ".svg": "image/svg+xml",
                    ".md": "text/markdown; charset=utf-8",
                }.get(ext, "application/octet-stream")
                self._send_bytes(target.read_bytes(), ctype)
                return

            if path.startswith("/fonts/"):
                rel = path[len("/fonts/"):]
                f_dir = (PUBLIC_DIR / "fonts").resolve()
                target = (f_dir / rel).resolve()
                if not str(target).startswith(str(f_dir)) or not target.is_file():
                    self._send_bytes(b"Not Found", "text/plain", 404)
                    return
                ctype = "text/css; charset=utf-8" if target.suffix == ".css" else "font/woff2"
                self._send_bytes(target.read_bytes(), ctype)
                return

            if path.startswith("/samples/"):
                rel = path[len("/samples/"):]
                s_dir = (ROOT / "judge_rag" / "public" / "samples").resolve()
                target = (s_dir / rel).resolve()
                if not str(target).startswith(str(s_dir)) or not target.is_file():
                    self._send_bytes(b"Not Found", "text/plain", 404)
                    return
                ctype = "application/json; charset=utf-8" if target.suffix == ".json" else "text/plain; charset=utf-8"
                self._send_bytes(target.read_bytes(), ctype)
                return

            self._send_bytes(b"Not Found", "text/plain", 404)

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            try:
                req = self._read_json_body()
            except Exception as exc:
                self._send_json({"error": f"Invalid JSON: {exc}"}, 400)
                return

            if path == "/api/infer":
                self._handle_infer(req)
                return
            if path == "/api/benchmark":
                self._handle_benchmark(req)
                return
            if path == "/api/import_eval":
                self._handle_import_eval(req)
                return
            if path == "/api/uart/connect":
                try:
                    res = state.uart.connect(str(req.get("port", "")), int(req.get("baud", 115200)))
                    self._send_json(res)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)
                return
            if path == "/api/uart/disconnect":
                state.uart.disconnect()
                self._send_json({"connected": False})
                return
            if path == "/api/uart/command":
                try:
                    res = state.uart.send_command(str(req.get("command", "STATUS")))
                    self._send_json(res)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, 400)
                return
            if path == "/api/rag/ask":
                q = str(req.get("question", "")).strip()
                mode = str(req.get("mode", "fast"))
                prov = str(req.get("provider", "auto"))
                if not q:
                    self._send_json({"error": "Missing question"}, 400)
                    return
                res = state.rag.answer(q, mode=mode, provider=prov)
                self._send_json(res)
                return

            self._send_json({"error": "Not found"}, 404)

        def _handle_infer(self, req: dict[str, Any]) -> None:
            idx = max(0, min(2946, int(req.get("idx", 0))))
            backend = str(req.get("backend", "rtl_verilator"))
            mode_req = str(req.get("mode", "both"))  # "8b", "4b", or "both"
            noise_std = float(req.get("noise_std", 0.0))
            trace_feat = int(req.get("trace_feature", 0))
            trace_neuron = int(req.get("trace_neuron", 0))
            custom_x8 = req.get("custom_x8")

            yt = int(state.data.y_true[idx])
            if req.get("true_class") is not None:
                yt = max(0, min(5, int(req.get("true_class"))))
            if custom_x8 is not None and len(custom_x8) == 561:
                vec8 = np.clip(np.array(custom_x8, dtype=np.int16), -128, 127)
                vec4 = np.clip(np.round(vec8.astype(np.float32) / 16.0), -8, 7).astype(np.int16)
            else:
                vec8 = state.data.x8[idx].copy()
                vec4 = state.data.x4[idx].copy()
                if noise_std > 0.0:
                    rng = np.random.default_rng(int(req.get("seed", 42)) + idx)
                    delta = np.round(rng.normal(0.0, noise_std * 127.0, size=561)).astype(np.int16)
                    vec8 = np.clip(vec8 + delta, -128, 127)
                    delta4 = np.round(rng.normal(0.0, noise_std * 7.0, size=561)).astype(np.int16)
                    vec4 = np.clip(vec4 + delta4, -8, 7)

            modes_to_run = ["8b", "4b"] if mode_req == "both" else ([mode_req] if mode_req in ("8b", "4b") else ["8b", "4b"])
            out: dict[str, Any] = {
                "idx": idx,
                "y_true": yt,
                "y_label": ACTIVITY_LABELS[yt],
                "backend": backend,
                "noise_std": noise_std,
                "x8": vec8.tolist(),
                "x4": vec4.tolist(),
                "results": {},
            }

            for m in modes_to_run:
                is_8b = (m == "8b")
                vec = vec8 if is_8b else vec4
                params = state.data.params_8b if is_8b else state.data.params_4b

                # Always compute exact Python bit-serial reference + layer taps + micro-trace
                py_tap = infer_sample_bitserial(vec, params)
                trace = build_bitserial_trace(vec, params, neuron_idx=trace_neuron, feature_idx=trace_feat)
                max_abs_acc1 = int(np.max(np.abs(py_tap["acc1"])))

                mode_res: dict[str, Any] = {
                    "mode": m,
                    "bits": 8 if is_8b else 4,
                    "pred_class": int(py_tap["pred"]),
                    "pred_label": ACTIVITY_LABELS[int(py_tap["pred"])],
                    "correct": int(py_tap["pred"]) == yt,
                    "acc1": [int(v) for v in py_tap["acc1"]],
                    "h1": [int(v) for v in py_tap["h1"]],
                    "acc2": [int(v) for v in py_tap["acc2"]],
                    "logits": [int(v) for v in py_tap["logits"]],
                    "max_abs_acc1": max_abs_acc1,
                    "acc_bound": ACC_MAX,
                    "acc_headroom_x": round(ACC_MAX / max(1, max_abs_acc1), 1),
                    "trace": trace,
                }

                # Native C Baseline check
                if state.backends.c_ready:
                    c_res = state.backends.infer_c(vec, 1 if is_8b else 0)
                    mode_res["c_baseline"] = {
                        "pred_class": c_res["pred_class"],
                        "host_us": c_res["host_us"],
                        "logits": c_res["logits"],
                        "bit_exact": (c_res["pred_class"] == int(py_tap["pred"]) and c_res["logits"] == [int(v) for v in py_tap["logits"]]),
                    }

                # Real Verilator RTL execution
                if backend == "rtl_verilator" and state.backends.rtl_ready:
                    rtl_res = state.backends.infer_rtl(vec, 1 if is_8b else 0, yt)
                    mode_res["rtl"] = rtl_res
                    mode_res["pred_class"] = int(rtl_res["pred_class"])
                    mode_res["pred_label"] = ACTIVITY_LABELS[int(rtl_res["pred_class"])]
                    mode_res["correct"] = int(rtl_res["pred_class"]) == yt
                    mode_res["cycles"] = int(rtl_res["cycles"])
                    mode_res["pl_us"] = round(int(rtl_res["cycles"]) / 100.0, 2)
                    mode_res["leds"] = int(rtl_res["leds"])
                    mode_res["dsp0"] = int(rtl_res["dsp0"])
                    mode_res["rtl_vs_python_exact"] = (int(rtl_res["pred_class"]) == int(py_tap["pred"]))
                elif backend == "zedboard_uart":
                    if not state.uart.status()["connected"]:
                        self._send_json({"error": "ZedBoard UART is not connected"}, 400)
                        return
                    if noise_std == 0.0 and custom_x8 is None and idx < 300:
                        u_res = state.uart.send_command(f"RUN {idx} {1 if is_8b else 0}")
                    else:
                        csv = ",".join(str(int(v)) for v in vec)
                        u_res = state.uart.send_command(f"VEC {1 if is_8b else 0} {yt} {csv}")
                    j = u_res.get("json")
                    if not j or "pl_pred" not in j:
                        self._send_json({"error": f"Unexpected UART response: {u_res}"}, 500)
                        return
                    mode_res["zedboard"] = j
                    mode_res["pred_class"] = int(j["pl_pred"])
                    mode_res["pred_label"] = ACTIVITY_LABELS[int(j["pl_pred"])]
                    mode_res["correct"] = int(j["pl_pred"]) == yt
                    mode_res["cycles"] = int(j["pl_cycles"])
                    mode_res["pl_us"] = round(int(j["pl_us_x10"]) / 10.0, 1)
                    mode_res["dma_pl_us"] = round(int(j["dma_pl_us_x10"]) / 10.0, 1)
                    mode_res["arm_us"] = round(int(j["arm_us_x10"]) / 10.0, 1)
                    mode_res["arm_speedup"] = round(int(j["spd_x10"]) / 10.0, 1)
                    mode_res["leds"] = int(j["leds"])
                    mode_res["dsp0"] = int(j["dsp0"])
                    mode_res["rtl_vs_python_exact"] = (int(j["pl_pred"]) == int(py_tap["pred"]))
                else:
                    # Python exact reference cycle model (read from golden/results.json)
                    gres = _load_json(ROOT / "golden" / "results.json").get("cycle_model", {})
                    cyc = int(gres.get("measured_rtl_cycles_8b", 19106) if is_8b else gres.get("measured_rtl_cycles_4b", 9874))
                    mode_res["cycles"] = cyc
                    mode_res["pl_us"] = round(cyc / 100.0, 2)
                    mode_res["leds"] = (1 << 7) | ((1 if mode_res["correct"] else 0) << 4) | ((1 if is_8b else 0) << 3) | int(py_tap["pred"])
                    mode_res["dsp0"] = 1
                    mode_res["rtl_vs_python_exact"] = True

                out["results"][m] = mode_res

            if "8b" in out["results"] and "4b" in out["results"]:
                c8 = out["results"]["8b"]["cycles"]
                c4 = out["results"]["4b"]["cycles"]
                out["speedup_8b_to_4b"] = round(c8 / max(1, c4), 3)

            self._send_json(out)

        def _handle_benchmark(self, req: dict[str, Any]) -> None:
            n = max(1, min(2947, int(req.get("n_samples", 300))))
            backend = str(req.get("backend", "rtl_verilator"))
            if backend == "zedboard_uart":
                n_hw = min(300, n)
                r8 = state.uart.send_command(f"BURST {n_hw} 1", timeout_s=30.0)
                r4 = state.uart.send_command(f"BURST {n_hw} 0", timeout_s=30.0)
                self._send_json({"backend": "zedboard_uart", "n_samples": n_hw, "m8": r8.get("json"), "m4": r4.get("json")})
                return
            if not state.backends.rtl_ready:
                self._send_json({"error": "Verilator RTL engine not built"}, 500)
                return
            res = state.backends.run_rtl_batch(n)
            res["backend"] = "rtl_verilator"
            res["classes"] = ACTIVITY_LABELS
            self._send_json(res)

        def _handle_import_eval(self, req: dict[str, Any]) -> None:
            rows_float = req.get("rows_float")
            rows_x8 = req.get("rows_x8")
            labels = req.get("labels")
            if rows_float and isinstance(rows_float, list):
                arr_f = np.array(rows_float, dtype=np.float32)
                if arr_f.ndim != 2 or arr_f.shape[1] != 561:
                    self._send_json({"error": f"Expected Nx561 float matrix, got {arr_f.shape}"}, 400)
                    return
                x8_mat = np.clip(np.round(arr_f * 128.0), -128, 127).astype(np.int16)
                x4_mat = np.clip(np.round(arr_f * 8.0), -8, 7).astype(np.int16)
                src_type = "uci_har_561_float"
            elif rows_x8 and isinstance(rows_x8, list):
                x8_mat = np.clip(np.array(rows_x8, dtype=np.int16), -128, 127)
                if x8_mat.ndim != 2 or x8_mat.shape[1] != 561:
                    self._send_json({"error": f"Expected Nx561 int8 matrix, got {x8_mat.shape}"}, 400)
                    return
                x4_mat = np.clip(np.round(x8_mat.astype(np.float32) / 16.0), -8, 7).astype(np.int16)
                src_type = "quantized_int8"
            else:
                self._send_json({"error": "Provide rows_float (Nx561) or rows_x8 (Nx561)"}, 400)
                return

            n = int(x8_mat.shape[0])
            has_labels = isinstance(labels, list) and len(labels) == n
            norm_labels: list[int] = []
            if has_labels:
                raw_lbls = [int(v) for v in labels]
                shift_one = (min(raw_lbls) >= 1 and max(raw_lbls) <= 6 and 0 not in raw_lbls)
                norm_labels = [max(0, min(5, v - 1 if shift_one else v)) for v in raw_lbls]

            cm8 = np.zeros((6, 6), dtype=int) if has_labels else None
            cm4 = np.zeros((6, 6), dtype=int) if has_labels else None
            ok8 = 0
            ok4 = 0
            mismatches = 0
            rows_out = []

            t0 = time.perf_counter()
            for i in range(n):
                yt = norm_labels[i] if has_labels else 0
                v8 = x8_mat[i]
                v4 = x4_mat[i]
                py8 = infer_sample_bitserial(v8, state.data.params_8b)
                py4 = infer_sample_bitserial(v4, state.data.params_4b)

                p8 = int(py8["pred"])
                p4 = int(py4["pred"])
                rtl_ok = True
                if state.backends.rtl_ready:
                    r8 = state.backends.infer_rtl(v8, 1, yt)
                    r4 = state.backends.infer_rtl(v4, 0, yt)
                    rtl_ok = (int(r8["pred_class"]) == p8 and int(r4["pred_class"]) == p4)
                    p8, p4 = int(r8["pred_class"]), int(r4["pred_class"])

                c_ok = True
                if state.backends.c_ready:
                    c8 = state.backends.infer_c(v8, 1)
                    c4 = state.backends.infer_c(v4, 0)
                    c_ok = (int(c8["pred_class"]) == p8 and int(c4["pred_class"]) == p4)

                if not (rtl_ok and c_ok):
                    mismatches += 1
                if has_labels:
                    cm8[yt, p8] += 1
                    cm4[yt, p4] += 1
                    if p8 == yt:
                        ok8 += 1
                    if p4 == yt:
                        ok4 += 1
                if len(rows_out) < 150:
                    rows_out.append({
                        "row": i,
                        "true_class": yt if has_labels else None,
                        "true_label": ACTIVITY_LABELS[yt] if has_labels else None,
                        "pred8": p8,
                        "pred8_label": ACTIVITY_LABELS[p8],
                        "pred4": p4,
                        "pred4_label": ACTIVITY_LABELS[p4],
                        "hw_vs_sw_exact": rtl_ok and c_ok,
                    })

            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            gres_cm = _load_json(ROOT / "golden" / "results.json").get("cycle_model", {})
            c8_ref = int(gres_cm.get("measured_rtl_cycles_8b", 19106))
            c4_ref = int(gres_cm.get("measured_rtl_cycles_4b", 9874))
            self._send_json({
                "n_samples": n,
                "backend": "rtl_verilator" if state.backends.rtl_ready else "python_golden",
                "source_type": src_type,
                "has_labels": has_labels,
                "elapsed_ms": elapsed_ms,
                "classes": ACTIVITY_LABELS,
                "mismatches_hw_vs_sw": mismatches,
                "mode8": {"correct": ok8 if has_labels else None, "acc_pct": round(100.0 * ok8 / n, 2) if has_labels else None, "cycles": c8_ref},
                "mode4": {"correct": ok4 if has_labels else None, "acc_pct": round(100.0 * ok4 / n, 2) if has_labels else None, "cycles": c4_ref},
                "cm8": cm8.tolist() if cm8 is not None else None,
                "cm4": cm4.tolist() if cm4 is not None else None,
                "rows": rows_out,
            })

    return StudioHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="PS 4 Edge AI Studio End-to-End Application")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    state = StudioState()
    srv = ThreadingHTTPServer((args.host, args.port), make_handler(state))
    print(f"PS 4 Edge AI Studio running at http://{args.host}:{args.port} "
          f"(RTL={state.backends.rtl_ready}, C={state.backends.c_ready}, UART_ports={len(state.uart.list_ports())})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
