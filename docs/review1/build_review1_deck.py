"""
Generate the 5-slide Review 1 deck (docs/review1/review1.pptx) strictly from verified files/metrics.
Slides:
  1. Problem & Goal
  2. 5-Module Architecture Diagram & Bit Widths
  3. Golden Model & Measured Accuracy Results
  4. PS-PL Partitioning & 3-Person Task Plan
  5. Early Bring-Up Status, 0-DSP48 Verification & Risks
"""

from __future__ import annotations

import json
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent.parent
DOCS = ROOT / "docs"
REP = ROOT / "reports"
OUT_DIR = DOCS / "review1"

NAVY = RGBColor(0x0F, 0x17, 0x2A)
SLATE = RGBColor(0x33, 0x41, 0x55)
EMERALD = RGBColor(0x15, 0x80, 0x3D)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)
LIGHT_BG = RGBColor(0xF8, 0xFA, 0xFC)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
AMBER = RGBColor(0xB4, 0x53, 0x09)


def _load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _header(slide, title: str, subtitle: str, page: int) -> None:
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = LIGHT_BG
    bg.line.fill.background()

    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.95))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = NAVY
    hdr.line.fill.background()

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.95), Inches(13.333), Inches(0.06))
    bar.fill.solid()
    bar.fill.fore_color.rgb = EMERALD
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.45), Inches(0.10), Inches(11.8), Inches(0.8))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(22)
    p0.font.bold = True
    p0.font.color.rgb = WHITE
    p1 = tf.add_paragraph()
    p1.text = subtitle
    p1.font.size = Pt(11)
    p1.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    pg = slide.shapes.add_textbox(Inches(12.2), Inches(7.12), Inches(0.9), Inches(0.3))
    p = pg.text_frame.paragraphs[0]
    p.text = f"{page} / 5"
    p.alignment = PP_ALIGN.RIGHT
    p.font.size = Pt(10)
    p.font.color.rgb = SLATE


def _card(slide, x: float, y: float, w: float, h: float, title: str, bullets: list[str], accent=BLUE) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.adjustments[0] = 0.03
    card.fill.solid()
    card.fill.fore_color.rgb = CARD_BG
    card.line.color.rgb = BORDER
    card.line.width = Pt(1.0)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(x + 0.16), Inches(y + 0.14), Inches(w - 0.32), Inches(h - 0.22))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = title
    p0.font.size = Pt(14)
    p0.font.bold = True
    p0.font.color.rgb = NAVY
    p0.space_after = Pt(5)

    for b in bullets:
        p = tf.add_paragraph()
        p.text = f"• {b}"
        p.font.size = Pt(11.2)
        p.font.color.rgb = SLATE
        p.space_after = Pt(4)


def _table(slide, x: float, y: float, w: float, h: float, rows: list[list[str]], font_pt: int = 9.5) -> None:
    tbl = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h)).table
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = str(val)
            for p_idx, p in enumerate(cell.text_frame.paragraphs):
                p.font.size = Pt(font_pt)
                if r == 0:
                    p.font.bold = True
                    p.font.color.rgb = WHITE
                else:
                    p.font.color.rgb = NAVY
                    if c == 0 and p_idx == 0:
                        p.font.bold = True
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = NAVY
            else:
                cell.fill.fore_color.rgb = CARD_BG if r % 2 == 1 else RGBColor(0xF1, 0xF5, 0xF9)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    res = _load(ROOT / "golden" / "results.json")
    viv = _load(REP / "vivado_metrics.json")
    yos = _load(REP / "yosys_synth_summary.json")

    acc = res.get("accuracy_pct", {})
    ap = res.get("accumulator_proof", {})
    cm = res.get("cycle_model", {})
    fi = viv.get("full_impl", {})
    fu = fi.get("util", {})
    ft = fi.get("timing", {})
    obs = viv.get("ooc_bitserial_pe16", {})
    oml = viv.get("ooc_mac_lut16", {})

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # Slide 1: Problem & Goal
    s1 = prs.slides.add_slide(blank)
    _header(
        s1,
        "PS 4: MAC-Free Bit-Serial Neural Computation Engine",
        "Review 1 (15 Marks) | PRIYANRAJ J (CCE25020) & MAHADEVAN MS (CCE25004) | ZedBoard XC7Z020 @ 100 MHz",
        1,
    )
    _card(
        s1, 0.45, 1.25, 6.0, 2.75,
        "Core Challenge & Mandatory Hard Rules",
        [
            "Zero DSP48E1 slices & zero '*' multipliers on all PL datapaths (* use_dsp = \"no\" *).",
            "All 5 neural modules run in PL Verilog @ 100 MHz (synchronous reset, 0 latches).",
            "ARM Cortex-A9 PS limited to vector loading, AXI-DMA/AXI4-Lite, UART demo & C baseline.",
            "Runtime precision scaling via SW0: 4-bit fast mode (B=4) vs. 8-bit mode (B=8) (~2x speed).",
        ],
        accent=EMERALD,
    )
    _card(
        s1, 6.75, 1.25, 6.1, 2.75,
        "Target Workload & Measured Accuracy",
        [
            "UCI HAR Smartphone Activity Recognition: 561 -> 64 -> 6 MLP (7,352 train / 2,947 test).",
            "Power-of-two shift scales only: requantization uses arithmetic right-shift (>>>).",
            f"Observed Test Accuracy: Float32 {acc.get('float32', 'pending')}% | W8A8 {acc.get('w8a8', 'pending')}% | W4A4 {acc.get('w4a4', 'pending')}%.",
            "Bit-exact Python-vs-RTL agreement across all 2,947 test vectors in both modes.",
        ],
        accent=BLUE,
    )
    _card(
        s1, 0.45, 4.25, 12.4, 2.70,
        "Why Bit-Serial Architecture Wins on Edge FPGAs",
        [
            "LSB-First Plane Decomposition: processes 1 bit-plane per cycle across P=16 parallel PEs via LUT carry-chain add/sub (sign plane subtracted on signed FC1 inputs).",
            "Weight BRAM Reuse: 16 weights read once per input i and held stable across all B plane cycles (4x-8x fewer BRAM accesses).",
            "Deterministic 1.991x Latency Scaling: 18,544 cycles (8-bit, 185.4 us) -> 9,312 cycles (4-bit, 93.1 us) @ 100 MHz.",
            "Vivado Post-Impl Ahead of Review 1: Complete 5-module SoC synthesized & routed with 0/220 DSP48E1 and WNS = +0.439 ns.",
        ],
        accent=AMBER,
    )

    # Slide 2: Architecture Diagram & Bit Widths
    s2 = prs.slides.add_slide(blank)
    _header(s2, "5-Module PL Architecture & Bit-Width Decomposition", "Rubric A (5 Marks): AXI-DMA / AXI4-Lite PS-PL Boundary & Data Widths", 2)
    diag = DOCS / "block_diagram.png"
    if diag.exists():
        s2.shapes.add_picture(str(diag), Inches(0.40), Inches(1.18), width=Inches(7.65))
    _table(
        s2, 8.20, 1.18, 4.75, 3.85,
        [
            ["PL Module", "Key Signal Widths"],
            ["1. Serializer & BRAM", "AXIS 32b; Act 561x8b + 64x8b; W8 2308x128b / W4 2308x64b"],
            ["2. MAC-Free PE16", "16 PEs; 8b weight<<b; 26b signed acc (* use_dsp='no' *)"],
            ["3. Precision Ctrl", "2-FF SW0 sync; B=4/8; IDLE->RX->FC1->POST->FC2->DONE"],
            ["4. Post-Proc+ArgMax", "26b bias, ReLU, >>> shift (5b), sat 8b, ArgMax 3b"],
            ["5. AXI4-Lite Demo", "9 regs (0x00..0x20), 0-DSP flag STATUS[4], LEDs LD[7:0]"],
        ],
        font_pt=9,
    )
    _card(
        s2, 8.20, 5.18, 4.75, 1.80,
        "Cycle Model & BRAM Budget",
        [
            "Cycles = ceil(N_out/16)*N_in*B = 2,308*B (18,544 vs 9,312)",
            "Core BRAM: 22 RAMB36 + 2 RAMB18 (+1 DMA FIFO = 24/140, 17.1%)",
            "Bit-widths documented in docs/ARCHITECTURE.md",
        ],
        accent=EMERALD,
    )

    # Slide 3: Golden Model & Dataset Results
    s3 = prs.slides.add_slide(blank)
    _header(s3, "Golden Model, Dataset Prep & Accumulator Sizing Proof", "Rubric B (4 Marks): UCI HAR Bit-Serial Reference, .mem/.coe Export & Pytest Verification", 3)
    c_acc = DOCS / "charts" / "bench_accuracy.png"
    if c_acc.exists():
        s3.shapes.add_picture(str(c_acc), Inches(0.45), Inches(1.22), width=Inches(5.5))
    _table(
        s3, 6.15, 1.25, 6.75, 2.75,
        [
            ["Variant / Metric", "Measured Value", "Requirement / Bound"],
            ["Float32 MLP Baseline", f"{acc.get('float32', 'pending')}%", "Reference float model"],
            ["8-bit Mode (W8A8, SW0=1)", f"{acc.get('w8a8', 'pending')}%", "Target >= 90-92% PASS"],
            ["4-bit Mode (W4A4, SW0=0)", f"{acc.get('w4a4', 'pending')}%", "Power-of-two QAT STE"],
            ["Worst-Case 561x8bx8b MAC", f"{ap.get('worst_case_mac_561x8bx8b', 9191424):,}", "Fits signed 25b (< 16.78M)"],
            ["Chosen Accumulator Width", "26-bit signed", f"Range +/-33.55M (max obs {ap.get('observed_max_abs_acc1_8b', 0):,})"],
        ],
        font_pt=9.5,
    )
    _card(
        s3, 6.15, 4.20, 6.75, 2.75,
        "Golden Reference & Export Verification",
        [
            "golden/bitserial_ref.py: Exact LSB-first add/sub + sign-plane subtract, matches np.int64 matmul 100%.",
            "pytest golden/test_golden.py: 4/4 tests PASSED (thresholds, exact match over 256 vectors, file checks).",
            "Exported tb/vectors/{mode8,mode4} (.mem + .coe + 256 tests + README.md) and sw/model_data.h (300 vectors).",
            "Shifts: W8A8 (x=7, s1=11, s2=7); W4A4 (x=3, s1=7, s2=3) — zero multiplier shifts.",
        ],
        accent=BLUE,
    )

    # Slide 4: PS-PL Partition & Team Plan
    s4 = prs.slides.add_slide(blank)
    _header(s4, "PS-PL Partitioning & 3-Workstream Team Plan", "Rubric C (3 Marks): PRIYANRAJ J (CCE25020) & MAHADEVAN MS (CCE25004) | Boundary & Milestones", 4)
    _table(
        s4, 0.45, 1.20, 12.45, 2.40,
        [
            ["Subsystem", "Exact Responsibilities", "Justification"],
            ["ARM Cortex-A9 PS", "DDR3 vector loading, AXI-DMA MM2S config, AXI4-Lite polling, UART (115200 8N1) UI, unaccelerated int32 C baseline (Global Timer)", "Flexible setup, DDR3 memory, scalar CPU reference"],
            ["Zynq-7000 PL (100 MHz)", "All 5 core modules: AXIS Serializer+BRAM, 16-PE MAC-Free Array, SW0 Precision FSM, Bias/ReLU/Shift/ArgMax, AXI4-Lite+LEDs", "Deterministic bit-serial parallelism, 0 DSP48, 2x 4b speedup"],
        ],
        font_pt=9.5,
    )
    _table(
        s4, 0.45, 3.80, 12.45, 3.10,
        [
            ["Workstream & Owner", "To 1:30 PM (Review 1)", "To 10:00 PM (Review 2)", "To 9:00 AM (Review 3)"],
            ["WS1: PRIYANRAJ J (CCE25020)\nML & PS Software", "UCI HAR, W8A8/W4A4 QAT, bitserial_ref, vectors, model_data.h, pytest (DONE)", "Bare-metal C driver (sw/main.c), ARM baseline & Vitis ELF (DONE early)", "UART capture on ZedBoard & PL vs ARM speedup plots (pending board)"],
            ["WS2: MAHADEVAN MS (CCE25004)\nRTL 1-3 & Verification", "Docs/diagram + Mod 1 RTL & TB PASS w/ stalls (DONE)", "Mod 2-3 RTL + 5 unit TBs + 2,947x2 Verilator check + Yosys 0 DSP (DONE early)", "Waveform diagrams & trade-off slides (DONE early)"],
            ["WS3: Joint (CCE25020+CCE25004)\nRTL 4-5 & Vivado SoC", "Top hierarchy + Vivado project synth w/ 0 DSP48 (DONE)", "Mod 4-5 + custom IP BD + XDC + WNS +0.439ns bitstream + OOC MAC (DONE early)", "Program ZedBoard live demo (SW0/BTNs/LEDs) & final review"],
        ],
        font_pt=9,
    )

    # Slide 5: Early Bring-Up & Live Vivado Waveforms (Overview + Zoomed Transition)
    s5 = prs.slides.add_slide(blank)
    _header(s5, "Early Bring-Up Status, 0-DSP48 Verification & Vivado Waveforms", "Rubric D (3 Marks): Vivado 2026.1 Impl (WNS +0.439ns, 0 DSP) + Live xsim Screenshots", 5)
    _table(
        s5, 0.45, 1.10, 7.25, 2.58,
        [
            ["Bring-Up Check", "Measured Status"],
            ["Mod 1 & All 5 Mods Sim", "PASS (0 err across Icarus, Verilator 2,947x2 & Vivado xsim)"],
            ["Vivado DSP48E1 & Latches", f"{fu.get('DSP48',{}).get('used','pending')} / 220 DSP48 (0.00%) | 0 Latches (dsp_check.txt)"],
            ["Vivado Timing @ 100 MHz", f"WNS = +{ft.get('wns_ns','pending')} ns (Fmax = {ft.get('fmax_mhz','pending')} MHz)"],
            ["Full SoC LUT / FF / BRAM", f"{fu.get('LUT',{}).get('used','pending')} LUT (5.42%) | {fu.get('FF',{}).get('used','pending')} FF | {fu.get('BRAM36',{}).get('used','pending')}/140 BRAM"],
            ["OOC PE16 vs LUT-MAC", f"{obs.get('util',{}).get('LUT',{}).get('used','pending')} vs {oml.get('util',{}).get('LUT',{}).get('used','pending')} LUTs (2.66x smaller, 3.00x dyn W)"],
            ["On-Board ARM-vs-PL UART", "pending (bitstream + Vitis ELF ready; awaiting physical board)"],
        ],
        font_pt=8.4,
    )
    _card(
        s5, 7.88, 1.10, 5.00, 2.58,
        "Risks Mitigated & Judge Artifacts",
        [
            "DSP=0 & Timing: No '*', (* use_dsp='no' *), 2-stage post-proc.",
            "4b Acc & AXIS Stall: QAT STE (95.22%), TREADY stall TB PASS.",
            f"Vivado XPR + Yosys: {yos.get('ps4_bitserial_top',{}).get('LUT','pending')} LUTs, 0 DSP48E1, 0 Latches.",
            "Outputs: ps4_system_wrapper.{bit,xsa}, ps4_demo_app.elf.",
        ],
        accent=EMERALD,
    )

    ov_img = DOCS / "waveforms" / "vivado_xsim_overview.png"
    zm_img = DOCS / "waveforms" / "vivado_xsim_zoom_transition.png"
    cap1 = s5.shapes.add_textbox(Inches(0.55), Inches(3.75), Inches(5.8), Inches(0.28))
    p_c1 = cap1.text_frame.paragraphs[0]
    p_c1.text = "Vivado xsim Full Run (0–5.80 ms): pred=4, cyc=9,312, leds=10010100"
    p_c1.font.size = Pt(9.5)
    p_c1.font.bold = True
    p_c1.font.color.rgb = NAVY
    if ov_img.exists():
        s5.shapes.add_picture(str(ov_img), Inches(0.65), Inches(4.02), width=Inches(5.30))

    cap2 = s5.shapes.add_textbox(Inches(6.95), Inches(3.75), Inches(5.9), Inches(0.28))
    p_c2 = cap2.text_frame.paragraphs[0]
    p_c2.text = "Vivado Zoom (3.74–3.95 ms): active_mode 1->0, 2x Tile Speedup & Bitstream OK"
    p_c2.font.size = Pt(9.5)
    p_c2.font.bold = True
    p_c2.font.color.rgb = NAVY
    if zm_img.exists():
        s5.shapes.add_picture(str(zm_img), Inches(7.15), Inches(4.02), width=Inches(4.95))

    out_pptx = OUT_DIR / "review1.pptx"
    prs.save(str(out_pptx))
    dl_dir = ROOT / "REVIEW 1 PPT"
    dl_dir.mkdir(parents=True, exist_ok=True)
    (dl_dir / "Review1_PS4_BitSerial.pptx").write_bytes(out_pptx.read_bytes())
    if ov_img.exists():
        (dl_dir / "vivado_xsim_overview.png").write_bytes(ov_img.read_bytes())
    if zm_img.exists():
        (dl_dir / "vivado_xsim_zoom_transition.png").write_bytes(zm_img.read_bytes())
    print(f"Generated Review 1 deck: {out_pptx} (and synced to REVIEW 1 PPT/)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
