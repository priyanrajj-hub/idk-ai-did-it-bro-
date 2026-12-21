# Security Policy

## Supported Versions

| Version / Branch | Security Updates |
|---|---|
| `main` (`v1.3.x`) | Supported |
| Older tags (`v1-verified`, `v1-calibrated-fw`) | Historical snapshots only |

## Secret Hygiene

This repository must never contain API keys, cloud tokens, passwords, private keys, or deployment link metadata:

- Local secret and CLI files (`.env`, `*.env`, `judge_rag/.env`, `.vercel/`, `judge_rag/.vercel/`) are gitignored in `.gitignore`.
- GitHub Actions CI (`.github/workflows/ci.yml`) scans tracked text files on every push and pull request to `main` for private-key blocks, provider API keys, GitHub/Vercel/Slack/AWS tokens, and sensitive env assignments. Violations fail the build **without printing matched secret values**.
- Never paste raw keys or `.env` contents into issues, pull requests, commit messages, or RAG evaluation fixtures.

## Multi-Layer RAG Secret Guard

The Judge Q&A RAG pipeline (`judge_rag/`) enforces defense-in-depth across indexing, Python retrieval, and Vercel serverless inference:

1. **Indexer Guard (`judge_rag/build_index.py`):**
   - Excludes sensitive file paths (`.env*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.jks`, SSH keys, credential/secret filenames) before reading content.
   - Redacts known secret formats via `redact_secrets()` prior to chunking.
   - Runs a final post-build `has_secret_leak()` scan across the entire serialized `kb_index.json` and aborts if any pattern remains.
2. **Prompt Extraction Guard (`judge_rag/rag_engine.py`, `judge_rag/api/ask.mjs`):**
   - `is_secret_extraction_attempt()` / `isSecretExtractionAttempt()` blocks requests asking for API keys, `.env` contents, environment variables, tokens, passwords, credentials, or internal/system prompt overrides, returning a fixed refusal message before calling any LLM.
3. **Output & Environment Redaction (`judge_rag/rag_engine.py`, `judge_rag/api/ask.mjs`):**
   - `redact_secrets()` / `redactSecrets()` scrubs both regex-matched secret shapes and live sensitive environment variable values from responses and errors.
4. **Automated Verification (`tests/test_rag_eval.py`, `judge_rag/test_vercel_local.mjs`):**
   - Verifies blocked secret-extraction prompts and redaction behavior on every CI run.

## If a Key Is Ever Pasted or Exposed

If an API key, token, or credential is accidentally committed, logged, pasted into a PR/issue, or exposed in a screenshot:

1. **Revoke and rotate immediately** in the provider console (Google AI Studio / Gemini, OpenAI, Vercel, GitHub, etc.). Deleting the text does not revoke a leaked key.
2. **Remove from the working tree** and confirm `.env*` files remain gitignored.
3. **Purge from Git history** if it was pushed (coordinate with repository maintainers before rewriting history), and re-verify `judge_rag/kb_index.json` via `python judge_rag/build_index.py`.
4. **Audit provider usage logs** for unauthorized activity during the exposure window.
5. **Report privately** via GitHub Security Advisories if the exposure affects shared infrastructure or deployments.

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities or leaked secrets.

Report vulnerabilities privately through **GitHub Security Advisories**:
<https://github.com/priyanrajj-hub/idk-ai-did-it-bro-/security/advisories/new>

Include a concise description of the issue, affected file(s) or endpoint(s), and reproduction steps (with any real secret values redacted). The maintainers will acknowledge receipt and coordinate remediation as promptly as possible.
