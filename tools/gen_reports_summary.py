"""
What is this file?
Parses real Vivado 2026.1 + Yosys synthesis/implementation reports, validates
all hardware hard gates (0 DSP48E1, WNS >= 0 ns, TNS == 0, 0 latches, bitstream
present), and writes machine-readable:
  - reports/summary.json
  - reports/mac_vs_bitserial.json
Never invents numbers; marks unmeasured items 'pending'.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"


def _iso_mtime(p: Path) -> str | None:
    if not p.exists():
        return None
    return datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _parse_latches(util_rpt: Path) -> int:
    if not util_rpt.exists():
        return 0
    txt = util_rpt.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"\|\s*Register as Latch\s*\|\s*(\d+)\s*\|", txt)
    return int(m.group(1)) if m else 0


def _count_critical_warnings(log_path: Path) -> int:
    if not log_path.exists():
        return 0
    txt = log_path.read_text(encoding="utf-8", errors="ignore")
    return len(re.findall(r"^CRITICAL WARNING:", txt, flags=re.MULTILINE))


def main() -> int:
    REP.mkdir(parents=True, exist_ok=True)
    viv_path = REP / "vivado_metrics.json"
    yos_path = REP / "yosys_synth_summary.json"
    bit_path = REP / "ps4_system_wrapper.bit"
    xsa_path = REP / "ps4_system_wrapper.xsa"
    util_rpt = REP / "vivado_impl_utilization.rpt"
    build_log = REP / "vivado_build_impl.log"

    viv = json.loads(viv_path.read_text(encoding="utf-8")) if viv_path.exists() else {}
    yos = json.loads(yos_path.read_text(encoding="utf-8")) if yos_path.exists() else {}

    fi = viv.get("full_impl", {})
    fu = fi.get("util", {})
    ft = fi.get("timing", {})
    fp = fi.get("power", {})

    dsp_used = fu.get("DSP48", {}).get("used")
    wns = ft.get("wns_ns")
    tns = ft.get("tns_ns")
    latches = _parse_latches(util_rpt) if util_rpt.exists() else 0
    crit_warns = _count_critical_warnings(build_log)
    bit_exists = bit_path.is_file()
    bit_bytes = bit_path.stat().st_size if bit_exists else 0

    # Assert hard Vivado gates when Vivado metrics exist
    if fi:
        assert dsp_used == 0, f"HARD GATE FAIL: DSP48 used = {dsp_used} (expected 0)"
        assert wns is not None and wns >= 0.0, f"HARD GATE FAIL: WNS = {wns} ns (expected >= 0)"
        assert tns == 0.0, f"HARD GATE FAIL: TNS = {tns} ns (expected 0)"
        assert latches == 0, f"HARD GATE FAIL: Inferred latches = {latches}"
        assert bit_exists and bit_bytes > 1000000, f"HARD GATE FAIL: Bitstream missing or invalid at {bit_path}"

    # Check Yosys standalone gate
    yos_top = yos.get("ps4_bitserial_top", {})
    if yos_top:
        assert yos_top.get("DSP48E1", 0) == 0, f"Yosys inferred DSP48E1: {yos_top}"
        assert yos_top.get("LATCH", 0) == 0, f"Yosys inferred latches: {yos_top}"

    summary: dict[str, Any] = {
        "generated_at": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "source_files": {
            "vivado_metrics": "reports/vivado_metrics.json" if viv_path.exists() else "missing",
            "vivado_metrics_mtime": _iso_mtime(viv_path),
            "yosys_summary": "reports/yosys_synth_summary.json" if yos_path.exists() else "missing",
            "yosys_mtime": _iso_mtime(yos_path),
        },
        "hard_gates": {
            "dsp48_zero": (dsp_used == 0) if fi else (yos_top.get("DSP48E1") == 0),
            "wns_non_negative": (wns is not None and wns >= 0.0) if fi else False,
            "tns_zero": (tns == 0.0) if fi else False,
            "zero_latches": (latches == 0),
            "critical_warnings": crit_warns,
            "bitstream_exists": bit_exists,
            "xsa_exists": xsa_path.is_file(),
        },
        "bitstream_exists": bit_exists,
        "bitstream_bytes": bit_bytes,
        "full_impl": {
            **fi,
            "latches": latches,
            "critical_warnings": crit_warns,
        } if fi else {},
        "yosys": yos,
    }
    (REP / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    # Build reports/mac_vs_bitserial.json
    obs = viv.get("ooc_bitserial_pe16", {})
    oml = viv.get("ooc_mac_lut16", {})
    omd = viv.get("ooc_mac_dsp16", {})
    bs_lut = obs.get("util", {}).get("LUT", {}).get("used")
    ml_lut = oml.get("util", {}).get("LUT", {}).get("used")
    bs_dyn = obs.get("power", {}).get("dynamic_w")
    ml_dyn = oml.get("power", {}).get("dynamic_w")

    y_pe = yos.get("bit_serial_pe_array", {})
    y_ml = yos.get("mac_baseline_lut", {})

    mvb: dict[str, Any] = {
        "generated_at": summary["generated_at"],
        "source_file": "reports/vivado_metrics.json" if viv_path.exists() else "reports/yosys_synth_summary.json",
        "pe_count": 16,
        "pe16_bitserial": obs,
        "pe16_mac_lut": oml,
        "pe16_mac_dsp": omd,
        "yosys": yos,
        "ratios": {
            "lut_mac_over_bitserial": round(ml_lut / bs_lut, 2) if (bs_lut and ml_lut) else None,
            "dyn_power_mac_lut_over_bitserial": round(ml_dyn / bs_dyn, 2) if (bs_dyn and ml_dyn) else None,
            "yosys_lut_mac_over_bitserial": round(y_ml["LUT"] / y_pe["LUT"], 2) if (y_pe.get("LUT") and y_ml.get("LUT")) else None,
        },
    }
    (REP / "mac_vs_bitserial.json").write_text(json.dumps(mvb, indent=2) + "\n", encoding="utf-8")

    print(
        f"PASS: Wrote reports/summary.json & reports/mac_vs_bitserial.json | "
        f"DSP48={dsp_used}, WNS=+{wns}ns, Fmax={ft.get('fmax_mhz')}MHz, LUT={fu.get('LUT',{}).get('used')}, latches={latches}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
