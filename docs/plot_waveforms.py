"""
Parse docs/waveforms/ps4_system_demo.vcd and render publication-quality PNG waveform figures:
  1. docs/waveforms/waveform_4b_vs_8b.png  : full 8-bit vs 4-bit inference timeline (sw0, busy, layer_sel, done_pulse, pred_class, cycle_count)
  2. docs/waveforms/waveform_zoom_detail.png : zoomed AXI4-Stream TVALID/TREADY stall + bit-serial plane_idx & sign_plane
"""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt


def parse_vcd(vcd_path: Path, target_signals: list[str]) -> tuple[dict[str, list[tuple[int, int]]], int]:
    id_to_names: dict[str, list[str]] = {}
    scope_stack: list[str] = []
    wanted_set = set(target_signals)
    series: dict[str, list[tuple[int, int]]] = {s: [] for s in target_signals}
    max_t = 0

    with vcd_path.open("r", encoding="utf-8", errors="ignore") as f:
        in_defs = True
        curr_t = 0
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if in_defs:
                if line.startswith("$scope"):
                    parts = line.split()
                    if len(parts) >= 3:
                        scope_stack.append(parts[2])
                elif line.startswith("$upscope"):
                    if scope_stack:
                        scope_stack.pop()
                elif line.startswith("$var"):
                    parts = line.split()
                    if len(parts) >= 5:
                        vid = parts[3]
                        vname = parts[4]
                        full = ".".join(scope_stack + [vname])
                        if full in wanted_set:
                            id_to_names.setdefault(vid, []).append(full)
                elif line.startswith("$enddefinitions"):
                    in_defs = False
                continue

            if line.startswith("#"):
                curr_t = int(line[1:])
                if curr_t > max_t:
                    max_t = curr_t
            elif line[0] in ("0", "1", "x", "z", "X", "Z"):
                val = 1 if line[0] == "1" else 0
                vid = line[1:]
                if vid in id_to_names:
                    for nm in id_to_names[vid]:
                        series[nm].append((curr_t, val))
            elif line[0] in ("b", "B"):
                sp = line.split()
                if len(sp) == 2:
                    bits_s, vid = sp[0][1:], sp[1]
                    if vid in id_to_names:
                        clean = bits_s.replace("x", "0").replace("z", "0")
                        val = int(clean, 2) if clean else 0
                        for nm in id_to_names[vid]:
                            series[nm].append((curr_t, val))
    return series, max_t


def _sample_step_series(events: list[tuple[int, int]], t_start: int, t_end: int, step_ps: int = 10000, preserve_pulses: bool = False) -> tuple[list[float], list[int]]:
    if not events:
        return [], []
    ts: list[float] = []
    vs: list[int] = []
    idx = 0
    cur = 0
    while idx < len(events) and events[idx][0] <= t_start:
        cur = events[idx][1]
        idx += 1
    for t in range(t_start, t_end + 1, step_ps):
        saw_high = False
        while idx < len(events) and events[idx][0] <= t:
            cur = events[idx][1]
            if cur > 0:
                saw_high = True
            idx += 1
        ts.append(t / 1e6)  # ps -> us
        vs.append(1 if (preserve_pulses and saw_high and cur == 0) else cur)
    return ts, vs


def _plot_digital_panel(ax, traces: list[tuple[str, list[tuple[int, int]], str, bool]], t0_ps: int, t1_ps: int, step_ps: int, title: str):
    n = len(traces)
    for row, (label, ev, color, is_bus) in enumerate(traces):
        y_base = n - 1 - row
        ts, vs = _sample_step_series(ev, t0_ps, t1_ps, step_ps, preserve_pulses=(not is_bus))
        if not ts:
            continue
        if is_bus:
            # Draw bus envelope + numeric transition annotations
            ax.step(ts, [y_base + (0.65 if v > 0 else 0.1) for v in vs], where="post", color=color, lw=1.4)
            ax.fill_between(ts, y_base + 0.1, [y_base + (0.65 if v > 0 else 0.1) for v in vs],
                            step="post", color=color, alpha=0.14)
            last_v = None
            last_x = -1e9
            span_us = (t1_ps - t0_ps) / 1e6
            for x, v in zip(ts, vs):
                if v != last_v and (x - last_x) > span_us * 0.05:
                    ax.text(x + span_us * 0.005, y_base + 0.36, str(v), fontsize=7.5, color=color, fontweight="bold")
                    last_x = x
                last_v = v
        else:
            ax.step(ts, [y_base + 0.1 + 0.6 * (1 if v else 0) for v in vs], where="post", color=color, lw=1.5)
        ax.text(t0_ps / 1e6 - (t1_ps - t0_ps) / 1e6 * 0.012, y_base + 0.35, label,
                ha="right", va="center", fontsize=8.5, fontweight="bold", color="#0f172a")
        ax.axhline(y_base, color="#e2e8f0", lw=0.7)

    ax.set_xlim(t0_ps / 1e6, t1_ps / 1e6)
    ax.set_ylim(-0.2, n + 0.1)
    ax.set_yticks([])
    ax.set_xlabel("Simulation Time (us @ 100 MHz)", fontsize=9.5, fontweight="bold")
    ax.set_title(title, fontsize=11, fontweight="bold", color="#0f172a", pad=8)
    ax.grid(axis="x", linestyle="--", alpha=0.4)


def main() -> int:
    vcd = Path(__file__).resolve().parent / "waveforms" / "ps4_system_demo.vcd"
    if not vcd.exists():
        raise FileNotFoundError(f"VCD not found: {vcd}")

    sigs = [
        "tb_ps4_system.dut.sw0",
        "tb_ps4_system.dut.active_mode",
        "tb_ps4_system.dut.s_axis_tvalid",
        "tb_ps4_system.dut.s_axis_tready",
        "tb_ps4_system.dut.rx_done",
        "tb_ps4_system.dut.busy",
        "tb_ps4_system.dut.layer_sel",
        "tb_ps4_system.dut.tile_idx",
        "tb_ps4_system.dut.plane_idx",
        "tb_ps4_system.dut.sign_plane",
        "tb_ps4_system.dut.pe_en",
        "tb_ps4_system.dut.done_pulse",
        "tb_ps4_system.dut.pred_class",
        "tb_ps4_system.dut.cycle_count",
        "tb_ps4_system.dut.leds",
    ]
    series, max_t = parse_vcd(vcd, sigs)

    # Overview waveform: full 8b + 4b inference (~290 us)
    fig, ax = plt.subplots(figsize=(12.5, 5.8), dpi=200)
    traces_over = [
        ("sw0 (1=8b, 0=4b)", series["tb_ps4_system.dut.sw0"], "#2563eb", False),
        ("active_mode", series["tb_ps4_system.dut.active_mode"], "#1d4ed8", False),
        ("rx_done", series["tb_ps4_system.dut.rx_done"], "#0891b2", False),
        ("busy", series["tb_ps4_system.dut.busy"], "#16a34a", False),
        ("layer_sel (0=FC1,1=FC2)", series["tb_ps4_system.dut.layer_sel"], "#7c3aed", False),
        ("tile_idx [1:0]", series["tb_ps4_system.dut.tile_idx"], "#9333ea", True),
        ("done_pulse", series["tb_ps4_system.dut.done_pulse"], "#dc2626", False),
        ("pred_class [2:0]", series["tb_ps4_system.dut.pred_class"], "#ea580c", True),
        ("cycle_count", series["tb_ps4_system.dut.cycle_count"], "#0f766e", True),
    ]
    _plot_digital_panel(
        ax, traces_over, 0, max_t, step_ps=200000,
        title="RTL Simulation Waveform: 8-bit Mode (19,106 cyc E2E = 191.1 us) vs. 4-bit Mode (9,874 cyc E2E = 98.7 us, 1.935x)"
    )
    fig.tight_layout()
    fig.savefig(vcd.parent / "waveform_4b_vs_8b.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # Zoomed detail around AXI-Stream stall + transition into bit-serial FC1 compute
    # Find rx_done first rising edge to center zoom window
    rx_t = next((t for t, v in series["tb_ps4_system.dut.rx_done"] if v == 1), 6000000)
    z0 = max(0, rx_t - 400000)
    z1 = min(max_t, rx_t + 600000)
    fig, ax = plt.subplots(figsize=(12.5, 5.2), dpi=200)
    traces_zoom = [
        ("s_axis_tvalid", series["tb_ps4_system.dut.s_axis_tvalid"], "#2563eb", False),
        ("s_axis_tready (backpressure)", series["tb_ps4_system.dut.s_axis_tready"], "#0284c7", False),
        ("rx_done", series["tb_ps4_system.dut.rx_done"], "#0891b2", False),
        ("busy", series["tb_ps4_system.dut.busy"], "#16a34a", False),
        ("pe_en", series["tb_ps4_system.dut.pe_en"], "#15803d", False),
        ("plane_idx [2:0] (LSB->MSB)", series["tb_ps4_system.dut.plane_idx"], "#7c3aed", True),
        ("sign_plane (sub on MSB)", series["tb_ps4_system.dut.sign_plane"], "#dc2626", False),
    ]
    _plot_digital_panel(
        ax, traces_zoom, z0, z1, step_ps=10000,
        title="Zoomed RTL Timing: AXI4-Stream Handshake -> Bit-Serial LSB-First Plane Loop & Sign-Plane Subtract"
    )
    fig.tight_layout()
    fig.savefig(vcd.parent / "waveform_zoom_detail.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("Generated waveform PNGs in docs/waveforms/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
