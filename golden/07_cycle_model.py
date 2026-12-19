"""
What is this file?
Step 7 of the Golden Model pipeline: computes the exact hardware clock-cycle
model (ceil(N_out / P) * N_in * B compute cycles + FSM prefetch/post overheads)
and reconciles simulation, RTL, and firmware cycle definitions.

Why it exists:
Proves the mathematical origin of 18,544 (8-bit) and 9,312 (4-bit) active compute
cycles vs 18,464 / 9,232 raw bit-plane cycles vs 19,106 / 9,874 AXIS-RX-inclusive cycles.

How to run:
  python3 golden/07_cycle_model.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import N_IN1, N_IN2, N_OUT1, N_OUT2, PE_COUNT, RESULTS_JSON_PATH, load_json


def compute_cycle_breakdown(mode_bits: int) -> dict[str, int | float]:
    tiles1 = math.ceil(N_OUT1 / PE_COUNT)  # 4 tiles
    tiles2 = math.ceil(N_OUT2 / PE_COUNT)  # 1 tile

    # Core bit-plane compute cycles: ceil(N_out / P) * N_in * B
    fc1_compute = tiles1 * N_IN1 * mode_bits
    fc2_compute = tiles2 * N_IN2 * mode_bits
    core_compute = fc1_compute + fc2_compute  # 2308 * B

    # Exact RTL FSM overhead (ST_PREFETCH + ST_POST + ST_POST_DRAIN):
    # Each FC1 tile: 1 prefetch + 16 post + 1 post_drain = 18 cycles (4 * 18 = 72)
    # FC2 tile:      1 prefetch +  6 post + 1 post_drain =  8 cycles (1 *  8 =  8)
    fsm_overhead = tiles1 * (1 + PE_COUNT + 1) + tiles2 * (1 + N_OUT2 + 1)  # 80 cycles
    active_pl_total = core_compute + fsm_overhead  # 2308 * B + 80 -> 18544 / 9312

    # Note on earlier ZedBoard COM14 RX-inclusive counter: +562 clocks to unpack 561 AXIS bytes
    axis_rx_cycles = N_IN1 + 1
    rx_inclusive = active_pl_total + axis_rx_cycles

    return {
        "mode_bits": mode_bits,
        "core_compute_cycles": core_compute,
        "fsm_overhead_cycles": fsm_overhead,
        "active_pl_cycles": active_pl_total,
        "us_at_100mhz": round(active_pl_total / 100.0, 2),
        "axis_rx_unpack_cycles": axis_rx_cycles,
        "rx_inclusive_cycles": rx_inclusive,
    }


def main() -> int:
    c8 = compute_cycle_breakdown(8)
    c4 = compute_cycle_breakdown(4)
    ratio = round(c8["active_pl_cycles"] / c4["active_pl_cycles"], 4)

    assert c8["active_pl_cycles"] == 18544
    assert c4["active_pl_cycles"] == 9312
    assert c8["rx_inclusive_cycles"] == 19106
    assert c4["rx_inclusive_cycles"] == 9874

    if RESULTS_JSON_PATH.exists():
        res = load_json(RESULTS_JSON_PATH)
        gm = res["cycle_model"]
        assert gm["measured_rtl_cycles_8b"] == c8["active_pl_cycles"]
        assert gm["measured_rtl_cycles_4b"] == c4["active_pl_cycles"]

    print(
        f"PASS: Cycle Model -> 8b: {c8['core_compute_cycles']} compute + {c8['fsm_overhead_cycles']} post = {c8['active_pl_cycles']} cyc ({c8['us_at_100mhz']} us) | "
        f"4b: {c4['core_compute_cycles']} compute + {c4['fsm_overhead_cycles']} post = {c4['active_pl_cycles']} cyc ({c4['us_at_100mhz']} us) | "
        f"ratio={ratio}x"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
