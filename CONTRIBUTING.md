# Contributing to PS 4 Bit-Serial Neural Computation Engine

Thank you for contributing to the **PS 4: MAC-Free Bit-Serial Neural Computation Engine** (`ps4-bitserial`). This guide covers branch workflow, coding conventions, local verification, and protected release artifacts.

## Branching & Commits

- Create a topic branch from `main` (for example, `feat/dma-bench`, `fix/imu-window`, or `docs/update-guide`).
- Keep pull requests focused on a single concern and follow [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).
- Do not push directly to `main` or force-push shared branches.

## Code Style

| Language / File | Convention |
|---|---|
| Verilog (`*.v`) | 4-space indentation, explicit bit widths, synchronous active-low/consistent resets, `(* use_dsp = "no" *)` and zero `*` operators in the compute path, zero inferred latches. |
| C / Headers (`*.c`, `*.h`) | 4-space indentation, fixed-width integers (`int8_t`, `int32_t`, `uint32_t`), `-Wall -Wextra` clean, `-O2` benchmark fairness preserved. |
| Python (`*.py`) | 4-space indentation, PEP 8, type annotations on new functions, `ruff`-friendly formatting (`line-length = 120` in `pyproject.toml`). |
| JavaScript / ESM (`*.mjs`, `*.js`) | 2-space indentation, ES modules in `judge_rag/`, double quotes, clean `node --check` validation. |
| Tcl / Makefile (`*.tcl`, `Makefile`) | 4-space indentation in Tcl; real TAB indentation in `Makefile`. |
| Markdown / YAML (`*.md`, `*.yml`) | 2-space indentation, relative repository links checked by `tools/check_links.py`, LF line endings. |

Use `.editorconfig` and `.gitattributes` in your editor to apply indentation and LF line endings automatically.

## Local Verification Commands

Run the full CI-equivalent suite locally before opening a pull request:

```bash
python judge_rag/build_index.py
python tests/test_number_consistency.py
python tools/check_links.py
pytest -v tests golden/test_golden.py app/test_end_to_end.py
node judge_rag/test_vercel_local.mjs
```

Additional useful targets:

- `make check-local` — runs golden model, RTL simulation (Icarus + Verilator), Yosys 0-DSP check, mock HIL tests, docs, site data, RAG index, and report generation without requiring Vivado/Vitis or a connected ZedBoard.
- `cd release && tr -d '\r' < SHA256SUMS.txt | sha256sum -c -` — verifies release binary integrity.

> **Hardware Flows:** AMD Vivado and Vitis builds (`make impl`, `make fw`) and physical ZedBoard UART benchmarks require local tool licenses and hardware. They are not executed on GitHub-hosted CI runners; instead, their outputs are gated and versioned under `reports/` and `release/`.

## Canonical Numbers & Documentation Hygiene

- Never fabricate, round, or reintroduce superseded figures. Canonical on-board ZedBoard results (`N=300`, `COM14`) live in `reports/benchmarks_n300.json`, hardware gates live in `reports/summary.json`, and full-test accuracy (`N=2,947`) lives in `golden/results.json`.
- Whenever `18,544` or `9,312` cycles are cited, label them explicitly as `compute+post only`.
- Never mark a status row with bare `FAIL` in active documentation; use honest `PARTIAL` or prose caveats where appropriate.
- Run `python tools/check_links.py` after moving or renaming Markdown files.

## Protected Artifacts (`release/`)

Do **not** modify, overwrite, or regenerate files inside `release/` in documentation, UI, or Python-only PRs:

- `release/BOOT.BIN`
- `release/ps4_demo_app.elf`
- `release/ps4_system_wrapper.bit`
- `release/ps4_system_wrapper.xsa`
- `release/SHA256SUMS.txt`

Only update `release/` after a clean, reproducible Vivado + Vitis rebuild on the target ZedBoard toolchain, followed by regenerating `release/SHA256SUMS.txt` and updating the matching `reports/` evidence.

## Pull Request Checklist

1. Zero DSP48E1 (`0/220`), zero latches, and timing closure (`WNS +1.413 ns`, `TNS 0`, `Fmax 116.46 MHz`) re-verified if `rtl/` or `vivado/` changed.
2. Zero secrets, API keys, `.env*`, or `.vercel/` files committed.
3. All local checks listed above pass, including `secret_scan=CLEAN` from `judge_rag/build_index.py`.
4. `release/` untouched unless hardware/firmware was rebuilt and re-checksummed.
5. Security Guard logic in `judge_rag/` remains intact.
