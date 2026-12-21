## Summary

Describe the change and why it is needed.

## Related Issue

Closes #

## Verification Checklist

- [ ] **Hardware gates (if `rtl/` or `vivado/` touched):** Verified locally in Vivado/Yosys with `0/220` DSP48E1, `0` latches, `WNS +1.413 ns` (or better), `TNS 0`, and `Fmax 116.46 MHz` (or updated reports committed with justification).
- [ ] **No secrets:** No API keys, tokens, `.env*`, or `.vercel/` files are staged or referenced.
- [ ] **Canonical metrics only:** No stale figures; N=300 COM14 numbers match `reports/benchmarks_n300.json`, and `18,544`/`9,312` (if cited) are explicitly labeled `compute+post only`.
- [ ] **Checks run locally:**
  - [ ] `python judge_rag/build_index.py` (`secret_scan=CLEAN`)
  - [ ] `python tests/test_number_consistency.py`
  - [ ] `python tools/check_links.py`
  - [ ] `pytest -v tests golden/test_golden.py app/test_end_to_end.py`
  - [ ] `node judge_rag/test_vercel_local.mjs`
- [ ] **Protected artifacts:** `release/` binaries and `release/SHA256SUMS.txt` are untouched unless rebuilt and re-checksummed from a clean Vivado/Vitis run.
