"""Generate crisp PNG and SVG architecture diagrams for Review 1 & final PPT."""

from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


def _box(ax, x, y, w, h, title, body, fc, ec, title_c="#0f172a"):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.10,rounding_size=0.16",
        linewidth=1.8, edgecolor=ec, facecolor=fc, zorder=2
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="top",
            fontsize=9.5, fontweight="bold", color=title_c, zorder=3)
    ax.text(x + w / 2, y + h - 0.66, body, ha="center", va="top",
            fontsize=7.8, color="#1e293b", linespacing=1.28, zorder=3)


def _arrow(ax, x1, y1, x2, y2, label="", color="#334155", rad=0.0, lx=None, ly=None):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=5.5,head_width=3.5",
        linewidth=1.6, color=color, zorder=4
    )
    ax.add_patch(arr)
    if label:
        mx = lx if lx is not None else (x1 + x2) / 2
        my = ly if ly is not None else (y1 + y2) / 2 + 0.16
        ax.text(mx, my, label, ha="center", va="center", fontsize=7.3,
                color=color, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=color, lw=0.5, alpha=0.95), zorder=5)


def build_architecture_diagram(out_dir: Path) -> None:
    fig, ax = plt.subplots(figsize=(15.0, 9.0), dpi=200)
    ax.set_xlim(0, 15.0)
    ax.set_ylim(0, 9.0)
    ax.axis("off")

    # Background containers: PS vs PL
    ps_bg = FancyBboxPatch((0.25, 0.45), 3.35, 8.15, boxstyle="round,pad=0.1,rounding_size=0.2",
                           fc="#eff6ff", ec="#1d4ed8", lw=2.0, ls="--", zorder=1)
    pl_bg = FancyBboxPatch((3.95, 0.45), 10.8, 8.15, boxstyle="round,pad=0.1,rounding_size=0.2",
                           fc="#f0fdf4", ec="#15803d", lw=2.0, zorder=1)
    ax.add_patch(ps_bg)
    ax.add_patch(pl_bg)

    ax.text(1.92, 8.32, "Zynq PS (ARM Cortex-A9)", ha="center", va="center",
            fontsize=11, fontweight="bold", color="#1e3a8a")
    ax.text(9.35, 8.32, "Zynq PL @ 100 MHz — 5 Mandatory Modules (0 DSP48E1, Zero '*')", ha="center", va="center",
            fontsize=11, fontweight="bold", color="#14532d")

    # PS Blocks
    _box(ax, 0.50, 6.10, 2.85, 1.75, "ARM Bare-Metal C",
         "Load UCI HAR Vectors\nAXI4-Lite Control\nUnaccelerated C Baseline\nUART Demo (115200 8N1)",
         "#dbeafe", "#2563eb")
    _box(ax, 0.50, 3.60, 2.85, 1.70, "DDR3 (512 MB)",
         "300+ Test Vectors (8b/4b)\nW8A8 & W4A4 Parameters",
         "#dbeafe", "#2563eb")
    _box(ax, 0.50, 1.00, 2.85, 1.80, "AXI-DMA (HP0)",
         "MM2S 32-bit AXI-Stream\n4 x 8b features / beat\nTVALID / TREADY / TLAST",
         "#bfdbfe", "#1d4ed8")

    # Top row in PL
    _box(ax, 4.30, 6.10, 3.10, 1.75, "5. AXI4-Lite & Demo IF",
         "axi_demo_if.v\nCTRL / STATUS / PRED\nCYCLES (4b vs 8b), ACC\n0-DSP48 Flag + LD[7:0]",
         "#fef9c3", "#ca8a04")

    _box(ax, 8.05, 6.10, 3.10, 1.75, "3. Precision Controller",
         "precision_ctrl_fsm.v\nSW0: 0=4b (B=4), 1=8b (B=8)\nFC1 (561->64) -> FC2 (64->6)\nTile & Plane Sequencer",
         "#dcfce7", "#16a34a")

    _box(ax, 11.80, 6.10, 2.65, 1.75, "ZedBoard Peripherals",
         "SW0 (F22): 4b/8b Toggle\nBTNs: Reset / Step\nLD[7:0] (T22..U14):\nClass, Mode, 0-DSP Flag",
         "#f1f5f9", "#475569")

    # Bottom row in PL (clean gap between y=4.6 and y=6.1 for routing!)
    _box(ax, 4.30, 1.15, 3.25, 3.55, "1. Serializer & BRAM Ctrl",
         "bit_serial_serializer_bram.v\n\nAXI-Stream Rx (backpressure)\nAct BRAM: 561x8b + 64x8b\nWeight BRAM (ram_style=block):\n  8b: 2308 x 128b\n  4b: 2308 x 64b\nLSB-first bit-plane b=0..B-1\n1 W read per B plane cycles",
         "#dcfce7", "#15803d")

    _box(ax, 8.15, 1.15, 2.90, 3.55, "2. MAC-Free PE Array",
         "bit_serial_pe_array.v\n\nP = 16 Parallel PEs\n(* use_dsp = \"no\" *)\nZero '*' multipliers\n26-bit Signed Accumulators\nacc +/- (sext(W) << b)\nSubtract on sign plane (FC1)\nAdd all planes (FC2 u-int)",
         "#bbf7d0", "#166534")

    _box(ax, 11.65, 1.15, 2.80, 3.55, "4. Post-Proc & ArgMax",
         "post_proc_argmax.v\n\n26b Signed Bias Add\nReLU (FC1 only)\nArith Shift (>>> shift)\nSaturate: [0,255]/[0,15]\n  & [-128,127]/[-8,7]\n6-Class Hardware ArgMax",
         "#dcfce7", "#15803d")

    # PS internal arrows
    _arrow(ax, 1.92, 6.10, 1.92, 5.30, "", "#1d4ed8")
    _arrow(ax, 1.92, 3.60, 1.92, 2.80, "HP0", "#1d4ed8", lx=2.25, ly=3.20)

    # PS <-> PL crossings
    _arrow(ax, 3.35, 6.95, 4.30, 6.95, "AXI4-Lite\n(GP0)", "#1d4ed8", lx=3.80, ly=7.38)
    _arrow(ax, 3.35, 1.95, 4.30, 1.95, "AXI-Stream\n32-bit", "#1d4ed8", lx=3.80, ly=2.38)

    # Top row arrows (routed cleanly above/between boxes)
    _arrow(ax, 7.40, 6.95, 8.05, 6.95, "ctrl", "#15803d", lx=7.72, ly=7.25)
    _arrow(ax, 11.80, 6.95, 11.15, 6.95, "SW0", "#475569", lx=11.48, ly=7.25)
    # LEDs routed cleanly over the top above box 3!
    _arrow(ax, 5.85, 7.85, 13.12, 7.85, "LD[7:0] (status, class, mode, 0-DSP)", "#ca8a04", rad=-0.08, lx=9.50, ly=8.05)

    # Module 3 -> Modules 1, 2, 4 in clean horizontal corridor y=5.40
    _arrow(ax, 8.70, 6.10, 5.95, 4.70, "addr, plane_b, mode", "#16a34a", lx=6.85, ly=5.55)
    _arrow(ax, 9.60, 6.10, 9.60, 4.70, "clr, en, sign", "#16a34a", lx=9.60, ly=5.42)
    _arrow(ax, 10.50, 6.10, 13.00, 4.70, "layer, shift", "#16a34a", lx=12.15, ly=5.55)

    # Datapath 1 -> 2 -> 4
    _arrow(ax, 7.55, 2.90, 8.15, 2.90, "16x8b W\nx_bit, b", "#166534", lx=7.85, ly=3.42)
    _arrow(ax, 11.05, 2.90, 11.65, 2.90, "16x26b\nacc", "#15803d", lx=11.35, ly=3.42)

    # Feedback paths cleanly routed in bottom corridor y=0.70 and middle corridor
    _arrow(ax, 13.05, 1.15, 5.92, 1.15, "FC1 h_q (8b/4b) writeback to Hidden BRAM", "#0f766e", rad=-0.12, lx=9.50, ly=0.68)
    _arrow(ax, 11.65, 4.35, 5.85, 6.10, "pred_class, done", "#ca8a04", rad=0.06, lx=8.10, ly=5.00)

    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "block_diagram.png", bbox_inches="tight", dpi=200)
    fig.savefig(out_dir / "block_diagram.svg", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    build_architecture_diagram(Path(__file__).resolve().parent)
    print("Generated clean docs/block_diagram.png and docs/block_diagram.svg")
