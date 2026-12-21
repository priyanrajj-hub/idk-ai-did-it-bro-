---
name: Feature Request
about: Propose an improvement to the bit-serial accelerator, tooling, docs, or workbench.
title: "[Feature]: "
labels: enhancement
assignees: ""
---

## Problem / Motivation

Describe the gap or workflow friction this change addresses.

## Proposed Solution

Outline the design, affected directories, and expected impact on LUT/FF/BRAM/DSP48E1 (if hardware-related).

## Acceptance Criteria

- [ ] Preserves zero DSP48E1 (`0/220`) and timing closure constraints (if RTL/Vivado change)
- [ ] Matches canonical test/metric guards (`tests/test_number_consistency.py`, `tools/check_links.py`)
- [ ] Does not expose credentials or weaken `judge_rag/` Secret Guard

## Alternatives Considered

Any other approaches you evaluated.
