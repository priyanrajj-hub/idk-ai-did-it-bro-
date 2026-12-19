# PS 4 Judge Q&A RAG Assistant (Review 1 Live Defense)

Ultra-fast RAG assistant built over all verified PS 4 docs, Verilog RTL, Vivado/Yosys reports, golden metrics, and Review 1 slides.

- **Live Vercel Production Deployment:** https://ps4-judge-rag.vercel.app
- **Serverless API (`judge_rag/api/`):** `api/health.mjs`, `api/ask.mjs` (`Gemini Flash-Lite` + BM25 + Instant Offline KB)
- **Static Frontend (`judge_rag/public/`):** `index.html`
- **Local Python UI (`judge_rag/app.py`):** runs on `http://127.0.0.1:8501`

## Quick Start (Local)
1. Create local `judge_rag/.env` (gitignored — NEVER commit API keys):
   ```env
   OPENAI_API_KEY=your_openai_key
   GEMINI_API_KEY=your_gemini_key
   ```
2. Rebuild index if docs change:
   ```powershell
   python judge_rag/build_index.py
   ```
3. Launch the fast web UI (`http://127.0.0.1:8501`):
   ```powershell
   python judge_rag/app.py
   ```
   Or query directly from CLI:
   ```powershell
   python judge_rag/rag_engine.py "Why is 4-bit mode ~2x faster than 8-bit?"
   ```
