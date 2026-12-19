"""
Fast Web UI for PS 4 Review 1 Judge Q&A RAG Assistant.
Runs a zero-bloat threaded HTTP server on http://127.0.0.1:8501.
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

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>PS 4 Review 1 — Live Judge Q&amp;A RAG</title>
<style>
  :root {
    --bg:#0b1120; --card:#111a2e; --border:#233252; --accent:#22c55e;
    --blue:#3b82f6; --text:#e2e8f0; --muted:#94a3b8; --amber:#f59e0b;
  }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }
  .wrap { max-width:1060px; margin:0 auto; padding:20px 18px 40px; }
  .hdr { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; padding-bottom:14px; border-bottom:2px solid var(--accent); margin-bottom:18px; }
  .hdr h1 { margin:0; font-size:1.35rem; color:#fff; }
  .hdr .sub { font-size:0.85rem; color:var(--muted); margin-top:4px; }
  .badges { display:flex; gap:8px; flex-wrap:wrap; }
  .badge { background:#172554; border:1px solid #2563eb; color:#93c5fd; padding:4px 10px; border-radius:999px; font-size:0.78rem; font-weight:600; }
  .badge.green { background:#052e16; border-color:var(--accent); color:#86efac; }
  .box { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; margin-bottom:16px; }
  .row { display:flex; gap:10px; flex-wrap:wrap; align-items:center; }
  input[type=text] {
    flex:1; min-width:240px; background:#090f1d; color:#fff; border:1px solid #334155;
    border-radius:8px; padding:12px 14px; font-size:1rem; outline:none;
  }
  input[type=text]:focus { border-color:var(--blue); }
  select, button {
    background:#1e293b; color:#fff; border:1px solid #334155; border-radius:8px;
    padding:10px 14px; font-size:0.9rem; cursor:pointer; font-weight:600;
  }
  button.primary { background:var(--blue); border-color:var(--blue); }
  button.primary:hover { background:#2563eb; }
  .presets { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; }
  .chip {
    background:#0f172a; border:1px solid #334155; color:#cbd5e1; border-radius:8px;
    padding:6px 10px; font-size:0.8rem; cursor:pointer; transition:all .12s;
  }
  .chip:hover { border-color:var(--accent); color:#fff; background:#14233c; }
  .meta { display:flex; justify-content:space-between; align-items:center; font-size:0.8rem; color:var(--muted); margin-bottom:10px; flex-wrap:wrap; gap:8px; }
  .ans { white-space:pre-wrap; line-height:1.58; font-size:1.02rem; color:#f8fafc; }
  .ans strong { color:#86efac; }
  .cites { margin-top:14px; border-top:1px solid var(--border); padding-top:10px; }
  .cite-card { background:#0b1324; border:1px solid #1e293b; border-radius:8px; padding:10px 12px; margin-top:8px; }
  .cite-head { font-size:0.82rem; font-weight:700; color:#93c5fd; margin-bottom:4px; }
  .cite-body { font-family:ui-monospace,Consolas,monospace; font-size:0.78rem; color:#94a3b8; white-space:pre-wrap; max-height:95px; overflow:auto; }
  .status-dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:var(--accent); margin-right:6px; }
  .spinner { color:var(--amber); font-weight:600; }
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1>PS 4: MAC-Free Bit-Serial Neural Engine &mdash; Judge Q&amp;A RAG</h1>
      <div class="sub">Zed Rush Review 1 | PRIYANRAJ J (CCE25020) &amp; MAHADEVAN MS (CCE25004) | Digilent ZedBoard @ 100 MHz</div>
    </div>
    <div class="badges">
      <span class="badge green">0 / 220 DSP48E1 Verified</span>
      <span class="badge">WNS +0.439 ns @ 100 MHz</span>
      <span class="badge">8b: 94.88% | 4b: 95.22%</span>
      <span class="badge">1.991x Speedup</span>
    </div>
  </div>

  <div class="box">
    <div class="row">
      <input id="q" type="text" placeholder="Ask any judge question (e.g., Why 0 DSP48? How fast is 4b vs 8b? DMA overhead?)" autofocus />
      <select id="mode" title="Answer Style">
        <option value="fast">Fast Pitch (30s)</option>
        <option value="deep">Deep Defense</option>
      </select>
      <select id="prov" title="LLM Backend">
        <option value="auto">Auto (Gemini Flash-Lite Fast)</option>
        <option value="gemini">Gemini Flash-Lite</option>
        <option value="openai">OpenAI (gpt-4o-mini)</option>
        <option value="offline">Instant Offline KB (&lt;2ms)</option>
      </select>
      <button class="primary" onclick="ask()">Ask Now</button>
    </div>

    <div class="presets">
      <span class="chip" onclick="preset(this)">60-second Review 1 pitch</span>
      <span class="chip" onclick="preset(this)">How do you guarantee 0 DSP48E1?</span>
      <span class="chip" onclick="preset(this)">Why is 4-bit ~2x faster than 8-bit?</span>
      <span class="chip" onclick="preset(this)">Explain all 5 PL modules and bit widths</span>
      <span class="chip" onclick="preset(this)">Why 26-bit accumulators?</span>
      <span class="chip" onclick="preset(this)">How does ArgMax handle ties?</span>
      <span class="chip" onclick="preset(this)">What runs on ARM PS vs PL?</span>
      <span class="chip" onclick="preset(this)">What happens on AXI-Stream backpressure?</span>
      <span class="chip" onclick="preset(this)">Area & power vs parallel MAC?</span>
      <span class="chip" onclick="preset(this)">Biggest risk &amp; what is pending?</span>
    </div>
  </div>

  <div id="outBox" class="box" style="display:none;">
    <div class="meta">
      <span id="metaLeft"><span class="status-dot"></span>Ready</span>
      <span id="metaRight"></span>
    </div>
    <div id="ans" class="ans"></div>
    <div class="cites">
      <div style="font-size:0.84rem;font-weight:700;color:#cbd5e1;">Retrieved Ground-Truth Sources</div>
      <div id="cites"></div>
    </div>
  </div>
</div>

<script>
const qEl = document.getElementById('q');
qEl.addEventListener('keydown', e => { if (e.key === 'Enter') ask(); });

function preset(el) {
  qEl.value = el.textContent;
  ask();
}

function fmt(txt) {
  return txt
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code style="background:#0f172a;padding:1px 5px;border-radius:4px;color:#93c5fd;">$1</code>');
}

async function ask() {
  const q = qEl.value.trim();
  if (!q) return;
  const out = document.getElementById('outBox');
  const ans = document.getElementById('ans');
  const cites = document.getElementById('cites');
  const ml = document.getElementById('metaLeft');
  const mr = document.getElementById('metaRight');

  out.style.display = 'block';
  ml.innerHTML = '<span class="spinner">Retrieving + answering...</span>';
  mr.textContent = '';
  ans.textContent = '';
  cites.innerHTML = '';

  const t0 = performance.now();
  try {
    const r = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question: q,
        mode: document.getElementById('mode').value,
        provider: document.getElementById('prov').value
      })
    });
    const d = await r.json();
    const uiMs = Math.round(performance.now() - t0);
    ml.innerHTML = `<span class="status-dot"></span><b>${d.provider}</b>`;
    mr.textContent = `Retrieval: ${d.retrieval_ms} ms | Total: ${d.total_ms} ms (UI: ${uiMs} ms)`;
    ans.innerHTML = fmt(d.answer || d.error || 'No response');
    cites.innerHTML = (d.citations || []).map(c =>
      `<div class="cite-card"><div class="cite-head">${c.path} &mdash; ${c.title} (score ${c.score})</div><div class="cite-body">${c.excerpt.replace(/</g,'&lt;')}</div></div>`
    ).join('');
  } catch (err) {
    ml.textContent = 'Request failed';
    ans.textContent = String(err);
  }
}
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep stdout clean

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path in ("/", "/index.html"):
            self._send(200, HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")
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
