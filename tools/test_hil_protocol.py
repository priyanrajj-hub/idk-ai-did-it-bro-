"""
Automated mock-serial protocol unit test for `tools/hil_test.py` & `docs/PROTOCOL.md`.
Uses a temporary output path (`tmp_path`) so real `reports/hil.json` stays strictly
reserved for physical ZedBoard measurements.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
GVEC = ROOT / "golden" / "vectors"


class _FakeSerial:
    def __init__(self, *args, **kwargs):
        self.gold_p8 = [int(s, 16) for s in (GVEC / "test_pred_8b_all.mem").read_text().splitlines() if s.strip()]
        self.gold_p4 = [int(s, 16) for s in (GVEC / "test_pred_4b_all.mem").read_text().splitlines() if s.strip()]
        self.gold_yt = [int(s, 16) for s in (GVEC / "test_y_true_all.mem").read_text().splitlines() if s.strip()]
        self.queue: list[bytes] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def reset_input_buffer(self) -> None:
        self.queue.clear()

    def flush(self) -> None:
        return

    def write(self, data: bytes) -> None:
        cmd = data.decode("utf-8").strip()
        if cmd.upper() == "PING":
            self.queue.append(b'@JSON {"cmd":"PING","ok":true,"magic":"0x5053","dsp":0,"dsp0":1,"sw0":1}\r\n')
        elif cmd == "status":
            self.queue.append(b'@JSON {"cmd":"status","magic":"0x5053","dsp":0,"dsp0":1,"sw0":1,"cyc4":9874,"cyc8":19106}\r\n')
        elif cmd == "regs":
            self.queue.append(b'@JSON {"cmd":"regs","magic":"0x5053","dsp":0,"dsp0":1,"regs":{"0x00":"0x00000000","0x04":"0x50530016","0x0C":19106}}\r\n')
        elif cmd.startswith("BOTH "):
            idx = int(cmd.split()[1])
            p8, p4, yt = self.gold_p8[idx], self.gold_p4[idx], self.gold_yt[idx]
            obj = {
                "cmd": "BOTH", "idx": idx, "truth": yt, "pred8": p8, "pred4": p4,
                "cycles8": 19106, "cycles4": 9874, "parity": True, "dsp": 0, "dsp0": 1,
                "m8": {"pred": p8, "arm_pred": p8, "cyc": 19106, "pl_us_x10": 1910, "arm_us_x10": 6800, "spd_x10": 35},
                "m4": {"pred": p4, "arm_pred": p4, "cyc": 9874, "pl_us_x10": 987, "arm_us_x10": 4200, "spd_x10": 42},
            }
            self.queue.append(("@JSON " + json.dumps(obj) + "\r\n").encode("utf-8"))
        elif cmd.startswith("infer features "):
            p8 = self.gold_p8[0]
            obj = {"cmd": "infer_features", "pred8": p8, "cycles8": 19106, "dsp": 0, "dsp0": 1}
            self.queue.append(("@JSON " + json.dumps(obj) + "\r\n").encode("utf-8"))
        elif cmd.startswith("sweep "):
            m8 = int(cmd.split()[1])
            obj = {
                "cmd": "sweep", "n": 300, "mode": m8, "cycles8": 19106, "cycles4": 9874,
                "pl_us_x10": 1910 if m8 else 987, "dma_pl_us_x10": 1960 if m8 else 1030,
                "arm_us_x10": 6800 if m8 else 4200, "spd_x10": 35 if m8 else 42, "dsp": 0, "dsp0": 1,
            }
            self.queue.append(("@JSON " + json.dumps(obj) + "\r\n").encode("utf-8"))

    def readline(self) -> bytes:
        return self.queue.pop(0) if self.queue else b""


def test_hil_protocol_against_mock_zedboard(tmp_path: Path) -> None:
    import hil_test  # noqa: E402

    fake_out = tmp_path / "hil_mock.json"
    with mock.patch.object(hil_test, "OUT_HIL", fake_out), \
         mock.patch.object(hil_test.serial, "Serial", _FakeSerial), \
         mock.patch.object(sys, "argv", ["hil_test.py", "--port", "MOCK_COM", "--samples", "5"]):
        rc = hil_test.main()
    assert rc == 0
    assert fake_out.is_file()
    data = json.loads(fake_out.read_text(encoding="utf-8"))
    assert data["status"] == "PASS" and data["mismatches"] == 0 and data["dsp48_used"] == 0
    assert data["cycles_8b"] == 19106 and data["cycles_4b"] == 9874
    assert data["pl_8b_us"] == 191.0 and data["pl_4b_us"] == 98.7


def test_hil_cli_mock_flag(tmp_path: Path) -> None:
    fake_out = tmp_path / "hil_mock.json"
    real_hil = ROOT / "reports" / "hil.json"
    existed_before = real_hil.exists()
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "hil_test.py"), "--mock", "--samples", "10", "--out", str(fake_out)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS [HIL-MOCK]" in proc.stdout
    assert fake_out.is_file()
    data = json.loads(fake_out.read_text(encoding="utf-8"))
    assert data["mock"] is True
    assert data["available"] is False
    assert data["status"] == "PASS"
    assert data["n_samples_verified"] == 10
    assert data["mismatches"] == 0
    assert data["dsp48_used"] == 0
    assert data["cycles_8b"] == 19106 and data["cycles_4b"] == 9874
    assert data["pl_8b_us"] == 191.0 and data["pl_4b_us"] == 98.7
    assert real_hil.exists() == existed_before

    # Guardrail: refusing to pollute real reports/hil.json with --mock data
    bad = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "hil_test.py"), "--mock", "--out", str(real_hil)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode != 0


def test_hil_cli_sw0_mock_check(tmp_path: Path) -> None:
    fake_out = tmp_path / "hil_sw0_mock.json"
    proc = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "hil_test.py"), "--mock", "--sw0-check", "--samples", "3", "--out", str(fake_out)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    data = json.loads(fake_out.read_text(encoding="utf-8"))
    assert data["sw0_toggle_check"]["verified"] is True
    assert data["sw0_toggle_check"]["before_mode"] != data["sw0_toggle_check"]["after_mode"]
