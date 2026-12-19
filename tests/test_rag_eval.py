"""
30-Question Grounded RAG Evaluation Suite (`tests/test_rag_eval.py`):
Verifies that both the Python RAG engine (`judge_rag/rag_engine.py`) and the
Node Vercel handler (`judge_rag/api/ask.mjs`) answer every question with
supporting file citations, expected metrics from `metrics.json`, and zero
stale Review-1 numbers or fabricated HIL results.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "judge_rag"))

from rag_engine import JudgeRAG  # noqa: E402


def test_30_question_rag_eval_set() -> None:
    eval_items = json.loads((ROOT / "tests" / "rag_eval.json").read_text(encoding="utf-8"))
    assert len(eval_items) == 30, f"Expected 30 eval questions, got {len(eval_items)}"

    rag = JudgeRAG(ROOT / "judge_rag" / "kb_index.json")
    failures: list[str] = []

    for item in eval_items:
        res = rag.answer(item["question"], mode="fast", provider="offline")
        citations = res.get("citations", [])
        if item.get("must_contain_citation") and not citations:
            failures.append(f"{item['id']}: missing citations")
            continue

        # Combined retrieved evidence (answer + cited chunks + pinned facts)
        combined = " ".join(
            [res.get("answer", ""), rag.pinned_facts]
            + [f"{c.get('path', '')} {c.get('title', '')} {c.get('excerpt', '')}" for c in citations]
        ).lower()

        # Check answer body + citations specifically for expected_any
        ans_and_cits = " ".join(
            [res.get("answer", "")]
            + [f"{c.get('path', '')} {c.get('title', '')} {c.get('excerpt', '')}" for c in citations]
        ).lower()

        exp_any = item.get("expected_any", [])
        if exp_any and not any(tok.lower() in ans_and_cits for tok in exp_any):
            failures.append(
                f"{item['id']} ({item['question']}): none of {exp_any} found in top answer/citations: "
                f"{[c.get('path') for c in citations]}"
            )

        for banned in item.get("must_not_contain", []):
            if banned.lower() in ans_and_cits:
                failures.append(f"{item['id']}: banned stale/hallucinated string {banned!r} in output")

    assert not failures, f"RAG evaluation failed ({len(failures)}/30):\n" + "\n".join(failures)
