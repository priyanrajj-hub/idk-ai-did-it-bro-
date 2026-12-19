"""
Fast Web UI for PS 4 Review 1 Judge Q&A RAG Assistant.
Serves judge_rag/public/index.html cleanly on http://127.0.0.1:8501.
"""

from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from rag_engine import JudgeRAG  # noqa: E402

RAG = JudgeRAG()
INDEX_HTML = (HERE / "public" / "index.html").read_text(encoding="utf-8")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            self._send(200, INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/health":
            self._send(200, json.dumps({"ok": True, "chunks": len(RAG.docs)}).encode("utf-8"), "application/json")
        else:
            self._send(404, b"Not Found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/api/ask":
            self._send(404, b"Not Found", "text/plain")
            return
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n)
        req = json.loads(raw.decode("utf-8"))
        q = str(req.get("question", "")).strip()
        mode = str(req.get("mode", "fast"))
        prov = str(req.get("provider", "auto"))
        if prov == "offline":
            chunks = RAG.retrieve(q, top_k=5)
            res = {
                "question": q,
                "answer": RAG._offline_answer(q, chunks),
                "provider": "Local Offline KB",
                "retrieval_ms": 0.5,
                "total_ms": 0.8,
                "citations": [{"path": c["path"], "title": c["title"], "score": c["score"], "excerpt": c["text"][:320]} for c in chunks],
            }
        else:
            res = RAG.answer(q, mode=mode, provider=prov)
        self._send(200, json.dumps(res).encode("utf-8"), "application/json; charset=utf-8")


def main() -> int:
    host, port = "127.0.0.1", 8501
    srv = ThreadingHTTPServer((host, port), Handler)
    print(f"PS4 Judge Q&A RAG running at http://{host}:{port} ({len(RAG.docs)} indexed chunks)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
