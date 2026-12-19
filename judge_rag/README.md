# PS 4 Judge Q&A RAG Assistant (Review 1 Live Defense)

Ultra-fast RAG assistant built over all verified PS 4 docs, Verilog RTL, Vivado/Yosys reports, golden metrics, and Review 1 slides.

## Quick Start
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
