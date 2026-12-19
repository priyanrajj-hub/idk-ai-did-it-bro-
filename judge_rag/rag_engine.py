"""
Ultra-fast Judge RAG Engine for PS 4 Review 1 & Technical Q&A:
  - In-memory BM25 retrieval (< 3 ms) over indexed project files
  - Pinned verified metrics snapshot so LLM never hallucinates utilization, accuracy, or cycles
  - Low-latency HTTP calls to Gemini / OpenAI with automatic failover + instant offline extractive fallback
  - Never prints or exposes API keys from judge_rag/.env
"""

from __future__ import annotations

import json
import math
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
INDEX_PATH = HERE / "kb_index.json"
ENV_PATH = HERE / ".env"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "are", "was",
    "were", "will", "not", "all", "can", "use", "only", "when", "then", "also",
    "have", "has", "each", "both", "one", "per", "via", "using", "our", "your",
    "how", "why", "what", "does", "you", "your", "tell", "about", "explain",
}


def load_env() -> dict[str, str]:
    env = dict(os.environ)
    if ENV_PATH.is_file():
        for raw in ENV_PATH.read_text(encoding="utf-8", errors="ignore").splitlines():
            ln = raw.strip()
            if not ln or ln.startswith("#") or "=" not in ln:
                continue
            k, v = ln.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def tokenize(text: str) -> list[str]:
    toks = re.findall(r"[a-z0-9_]+", text.lower())
    return [t for t in toks if len(t) > 1 and t not in STOPWORDS]


class JudgeRAG:
    def __init__(self, index_path: Path = INDEX_PATH) -> None:
        if not index_path.is_file():
            from build_index import main as build_main
            build_main()
        data = json.loads(index_path.read_text(encoding="utf-8"))
        self.pinned_facts: str = data["pinned_facts"]
        self.avg_dl: float = data["avg_dl"]
        self.idf: dict[str, float] = data["idf"]
        self.docs: list[dict[str, Any]] = data["docs"]
        self.env = load_env()

    def retrieve(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        q_toks = tokenize(query)
        # Boost exact domain synonyms for super crisp short-query matching
        expansions = {
            "dsp": ["dsp48", "dsp48e1", "use_dsp", "multiplier"],
            "4b": ["w4a4", "9312", "speedup", "sw0", "planes"],
            "8b": ["w8a8", "18544", "94.88", "planes"],
            "2x": ["1.991x", "18544", "9312", "ratio"],
            "dma": ["axi_dma", "tvalid", "tready", "564", "hp0", "cache"],
            "arm": ["ps", "cortex", "xtime_gettimer", "baseline", "uart"],
            "team": ["priyanraj", "mahadevan", "cce25020", "cce25004", "workstream"],
            "member": ["priyanraj", "mahadevan", "cce25020", "cce25004"],
            "vivado": ["wns", "0.439", "lut", "bram", "2883", "timing"],
            "timing": ["wns", "0.439", "100", "fmax", "104.59", "pipeline"],
            "argmax": ["post_proc_argmax", "tie", "logit", "class"],
            "acc": ["26", "9191424", "overflow", "signed"],
            "accumulator": ["26", "9191424", "overflow", "signed"],
            "bram": ["ramb36", "ramb18", "140", "24", "17.14"],
        }
        expanded = list(q_toks)
        for t in q_toks:
            expanded.extend(expansions.get(t, []))

        k1, b = 1.4, 0.65
        scored: list[tuple[float, dict[str, Any]]] = []
        for doc in self.docs:
            score = 0.0
            tf = doc["tf"]
            dl = max(1, doc["len"])
            for t in expanded:
                if t in tf:
                    f = tf[t]
                    idf = self.idf.get(t, 0.5)
                    score += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / self.avg_dl))
            # Prior boost for Review 1 QA / Architecture / Benchmarks docs
            p = doc["path"]
            if p.startswith("REVIEW 1 PPT/") or p in ("docs/QA_CHEATSHEET.md", "docs/ARCHITECTURE.md", "docs/partition_and_plan.md", "reports/BENCHMARKS.md"):
                score *= 1.25
            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        # Deduplicate to at most 2 chunks per file for broader citation diversity
        picked: list[dict[str, Any]] = []
        per_file: dict[str, int] = {}
        for sc, d in scored:
            if per_file.get(d["path"], 0) >= 2:
                continue
            per_file[d["path"]] = per_file.get(d["path"], 0) + 1
            picked.append({**d, "score": round(sc, 2)})
            if len(picked) >= top_k:
                break
        return picked

    def _build_prompts(self, question: str, chunks: list[dict[str, Any]], mode: str) -> tuple[str, str]:
        style = (
            "Answer in 3-5 crisp bullets (max ~110 words) ready to speak aloud to Zed Rush Review 1 judges."
            if mode == "fast"
            else "Give a thorough engineering answer (max ~220 words) with exact module names, equations, metrics, and trade-offs."
        )
        system = (
            "You are the technical spokesperson for Team PS 4 (PRIYANRAJ J - CCE25020, MAHADEVAN MS - CCE25004) at the Zed Rush FPGA Hackathon.\n"
            "Rules:\n"
            "1. Rely ONLY on the Verified Snapshot and Retrieved Context below. Never invent unmeasured values.\n"
            "2. If asked about on-board ARM vs PL ZedBoard timing/counts not yet captured on physical hardware, state honestly that on-board ARM/UART capture is pending board run while RTL/xsim cycles (18,544 vs 9,312) and Vivado post-impl timing (+0.439 ns, 0 DSP48) are already verified.\n"
            "3. Write clean plain text/Markdown (no LaTeX $...$ math delimiters) so every bullet reads cleanly on screen.\n"
            f"4. {style} Always mention the exact supporting file path(s) at the end."
        )
        ctx_parts = [f"[{c['path']} | {c['title']}]\n{c['text'][:1000]}" for c in chunks]
        user = (
            f"{self.pinned_facts}\n\n"
            "RETRIEVED CONTEXT:\n" + "\n---\n".join(ctx_parts) + "\n\n"
            f"JUDGE QUESTION: {question}"
        )
        return system, user

    def _call_openai(self, system: str, user: str, key: str, timeout: float = 8.0) -> str:
        body = json.dumps({
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
            "max_tokens": 350,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()

    def _call_gemini(self, system: str, user: str, key: str, timeout: float = 8.0) -> str:
        payload = json.dumps({
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0.1, "maxOutputTokens": 420},
        }).encode("utf-8")
        hdrs = {"Content-Type": "application/json", "x-goog-api-key": key}
        models = ("gemini-2.5-flash-lite", "gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-flash-latest")
        last_err: Exception | None = None
        for mdl in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent"
            try:
                req = urllib.request.Request(url, data=payload, headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except Exception as exc:  # noqa: BLE001
                last_err = exc
        raise RuntimeError(f"Gemini call failed: {last_err}")

    def _offline_answer(self, question: str, chunks: list[dict[str, Any]]) -> str:
        bullets = []
        for c in chunks[:3]:
            lines = [ln.strip() for ln in c["text"].splitlines() if ln.strip() and not ln.strip().startswith("#")]
            snippet = " ".join(lines[:3])[:280]
            bullets.append(f"- **{c['title']}** (`{c['path']}`): {snippet}")
        if not bullets:
            bullets.append(self.pinned_facts)
        return "Local KB Instant Summary (offline fallback):\n" + "\n".join(bullets)

    def answer(self, question: str, mode: str = "fast", provider: str = "auto") -> dict[str, Any]:
        t0 = time.perf_counter()
        chunks = self.retrieve(question, top_k=5)
        t_ret = (time.perf_counter() - t0) * 1000.0
        system, user = self._build_prompts(question, chunks, mode)

        ans_text = ""
        used_provider = "local_offline"
        errors: list[str] = []

        oai_key = self.env.get("OPENAI_API_KEY", "")
        gem_key = self.env.get("GEMINI_API_KEY", "")

        order: list[str]
        if provider == "openai":
            order = ["openai", "gemini"]
        elif provider == "gemini":
            order = ["gemini", "openai"]
        else:
            order = ["gemini", "openai"]

        for p in order:
            if p == "openai" and oai_key:
                try:
                    ans_text = self._call_openai(system, user, oai_key)
                    used_provider = "OpenAI gpt-4o-mini"
                    break
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"OpenAI: {type(exc).__name__}")
            elif p == "gemini" and gem_key:
                try:
                    ans_text = self._call_gemini(system, user, gem_key)
                    used_provider = "Gemini Flash-Lite"
                    break
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"Gemini: {type(exc).__name__}")

        if not ans_text:
            ans_text = self._offline_answer(question, chunks)

        total_ms = (time.perf_counter() - t0) * 1000.0
        return {
            "question": question,
            "answer": ans_text,
            "provider": used_provider,
            "retrieval_ms": round(t_ret, 2),
            "total_ms": round(total_ms, 1),
            "fallback_notes": errors,
            "citations": [
                {"path": c["path"], "title": c["title"], "score": c["score"], "excerpt": c["text"][:320]}
                for c in chunks
            ],
        }


if __name__ == "__main__":
    import sys
    rag = JudgeRAG()
    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "How do you guarantee 0 DSP48E1 slices?"
    res = rag.answer(q)
    print(f"[{res['provider']} | ret={res['retrieval_ms']}ms | total={res['total_ms']}ms]")
    print(res["answer"])
    print("\nSources:", [c["path"] for c in res["citations"]])
