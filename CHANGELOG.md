# Changelog

All notable changes to **PS 4: MAC-Free Bit-Serial Neural Computation Engine** (`ps4-bitserial`) are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.0] - 2026-12-21

### Added
- Industry-standard open-source governance and developer-experience files at the repository root: `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `CHANGELOG.md`, `CITATION.cff`, `.editorconfig`, `.gitattributes`, and `pyproject.toml`.
- GitHub Actions CI workflow (`.github/workflows/ci.yml`) running tracked-file secret scanning, `judge_rag/build_index.py`, `tests/test_number_consistency.py`, `tools/check_links.py`, `pytest -v tests golden/test_golden.py app/test_end_to_end.py`, `node judge_rag/test_vercel_local.mjs`, and `release/SHA256SUMS.txt` checksum verification.
- Pull request template (`.github/PULL_REQUEST_TEMPLATE.md`) and issue templates (`.github/ISSUE_TEMPLATE/bug_report.md`, `feature_request.md`, `config.yml`).
- Centralized documentation index (`docs/README.md`).

### Changed
- Consolidated root judge guides (`00_START_HERE_JUDGES.md` through `13_HOW_TO_REPRODUCE_AND_RELEASE_FILES.md`) and `START_HERE.md` into `docs/guides/` with updated relative links and streamlined root `README.md`.
- Updated link checker, number-consistency gate, and RAG indexer/retrieval boosts to reference `docs/guides/` and root OSS documentation.

## [1.2.0] - 2026-12-21

### Added
- Voice Q&A (speech-to-text and text-to-speech) in the Judge Q&A workbench (`judge_rag/`).
- Synthesized `repo://code_locations_map` and `repo://benchmarks_catalog` RAG knowledge entries for fast file-location and benchmark defense queries.
- Multi-layer Secret Guard across `judge_rag/build_index.py`, `judge_rag/rag_engine.py`, and `judge_rag/api/ask.mjs`, including sensitive path filtering, regex and environment-value redaction, extraction-attempt refusal, and automated CI/pytest guard coverage.

## [1.1.0] - 2026-12-20

### Fixed
- Eliminated 8-bit precision lock-in across WebSerial, Cloud offline, and IMU workbench modes so `SW0` / `BTND` toggles cleanly between 8-bit (`W8A8`) and 4-bit (`W4A4`).

### Changed
- Upgraded the software-side raw `128×6` IMU demo input extractor to a 361-feature `0.3 Hz` Butterworth pipeline (`91.67%` 8-bit / `83.33%` 4-bit accuracy on `N=12` real UCI HAR windows; software-side demo only, not wired to the ZedBoard PL).
- Removed the redundant `latCompareWrap` cycle-bar box from the web workbench UI.

## [1.0.1] - 2026-12-20

### Changed
- Merged `cleanup-review3` hygiene release standardizing canonical on-board ZedBoard `N=300` `COM14` metrics across active docs, reports, proofs, `metrics.json`, and the Review 3 deck:
  - ARM Cortex-A9 `-O2` baseline: `232.6 us` (8-bit) / `232.8 us` (4-bit)
  - PL alone @ `100 MHz`: `191.0 us` (`19,106` cycles, 8-bit) / `98.7 us` (`9,874` cycles, 4-bit)
  - Whole system (DMA+PL): `196.7 us` (8-bit) / `104.3 us` (4-bit)
  - Speedups: PL vs ARM `1.21x` (8-bit) / `2.35x` (4-bit); DMA+PL vs ARM `1.18x` (8-bit) / `2.23x` (4-bit); end-to-end 8-bit to 4-bit `1.935x`
- Added ARM baseline fairness audit (`docs/ARM_BASELINE_AUDIT.md`), automated number-consistency guard (`tests/test_number_consistency.py`), and Markdown relative link checker (`tools/check_links.py`).
- Archived superseded drafts and duplicate artifacts under `archive/`.

## [1.0.0] - 2026-12-19

### Added
- Initial end-to-end verified release (`v1-verified`) of the 5-module MAC-free bit-serial neural computation engine (`561->64->6` UCI HAR MLP) on Digilent ZedBoard (`xc7z020clg484-1`) at `100 MHz`:
  - Post-implementation gates: `0/220` DSP48E1, `0` latches, `WNS +1.413 ns`, `TNS 0`, `WHS +0.030 ns`, `Fmax 116.46 MHz`, `2,879` LUT (`5.41%`), `2,701` FF (`2.54%`), `24.5` BRAM36 (`17.5%`).
  - Full-test (`N=2,947`) accuracy: `94.67%` Float32, `94.88%` W8A8, `95.22%` W4A4 (`0` hardware-vs-golden mismatches across unit, system, Verilator, xsim, and post-implementation timing simulations).
  - Checksummed hardware/firmware deliverables in `release/` (`BOOT.BIN`, `ps4_demo_app.elf`, `ps4_system_wrapper.bit`, `ps4_system_wrapper.xsa`, `SHA256SUMS.txt`).
