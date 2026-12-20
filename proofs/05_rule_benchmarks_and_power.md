# Proof 05 — Complete Hardware Benchmarks & Power Table

- **Full SoC Utilization (`xc7z020clg484-1`):** LUTs `2879 / 53200 (5.41%)`, FFs `2701 / 106400 (2.54%)`, BRAM36 `24.5 / 140 (17.5%)`, DSP48 `0 / 220 (0.0%)`.
- **Power (`reports/power.rpt`):** Total `1.757 W` (Dynamic `1.61 W`, PS7 `1.539 W`, Static `0.147 W`, Confidence: **`Low`** — vectorless estimate).
- **On-Board PL vs ARM Cortex-A9 C (`-O2`):** 8b = `232.7 us (1.22x vs PL)`; 4b = `232.9 us (2.36x vs PL)`.
- **Throughput (FPS / `inf/s` @ `100 MHz`):** 8b = `5,234 inf/s PL / 5,086 inf/s DMA+PL / 4,297 inf/s ARM`; 4b = `10,128 inf/s PL / 9,588 inf/s DMA+PL / 4,294 inf/s ARM`.
