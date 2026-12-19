# Proof 07 — Power-of-Two QAT & 26-bit Accumulator Safety

- **Network:** UCI HAR `561 -> 64 -> 6` (`7,352` train, `2,947` test).
- **Quantization:** Float32 `94.6725%` -> Power-of-two QAT `W8A8` (`94.8761%`, shifts `11,7`) and `W4A4` (`95.2155%`, shifts `7,3`).
- **26-bit Signed Proof:** Worst case `561 * 128 * 128 = 9,191,424` (requires 25b signed); chosen `26b` signed `[-33,554,432, 33,554,431]` (`3.65x` headroom; observed max abs `337,081`).
