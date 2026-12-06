---
name: nexusrag-testing
description: >-
  Token- and time-efficient tiered verification strategy for NexusRAG backend
  Python scripts, Vite builds, and Playwright E2E tests on Windows/Linux.
  Activate when planning, running, or debugging tests or builds.
---

# NexusRAG Testing & Verification Runbook

Run ONLY the tier needed for your change. Avoid running external-LLM RAG E2E suites or rebuilding frontend bundles when only unrelated files changed.

## Environment Specifics (Windows & Linux)

- **Backend Python:** Suites in `backend/tests/` are standalone scripts (no `pytest` required; `test_rbac.py` is currently an empty placeholder).
  - Run from `backend/`: `python tests/<script>.py` (Windows venv: `.\venv\Scripts\python.exe tests\<script>.py`).
  - Chain multiple commands in PowerShell 5.1 with `; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }` (never `&&`).
- **Frontend Node/Playwright:**
  - Use `npm run build` in `frontend/`. On Windows if `node` is absent from default `PATH`, check Playwright's bundled `node.exe` under `$env:LOCALAPPDATA\ms-playwright-go\*\node.exe` and pass `.\node_modules\vite\bin\vite.js build`.
  - When scripting live `uvicorn` + `vite` harnesses in Python on Windows, redirect child `stdout`/`stderr` to files rather than un-drained `subprocess.PIPE` (which can deadlock once OS pipe buffers fill).

## Tiered Test Selection

1. **Tier 1 — Fast Syntax & Unit Checks (no live server required, run first after edits):**
   - Backend syntax/imports: `python -m compileall -q backend/app`
   - Security modules (in-process `ASGITransport`):
     - `python tests/test_guardrails.py`
     - `python tests/test_pii_scrubber.py`
     - `python tests/test_security_headers.py`
     - `python tests/test_token_blacklist.py`
     - `python tests/test_security_audit_logger.py`
2. **Tier 2 — Database-Backed Auth, Retrieval & Agent APIs (in-process `ASGITransport`):**
   - Auth & password rotation: `python tests/test_change_password.py` (cleans up its own ephemeral `@testcorp.com` users & audit rows).
   - Feature tiers (involve Qdrant/Gemini calls): `test_retrieval.py`, `test_tier1_nextgen_rag.py`, `test_tier2_multi_agent.py`, `test_tier3_observability.py`, `test_tier4_knowledge_ops.py`.
3. **Tier 3 — Frontend Build & Live Browser Suites (only when UI/routing/auth flow changed):**
   - Production bundle check: `vite build` (skip on backend-only changes).
   - Start backend (`uvicorn app.main:app --host 127.0.0.1 --port 8000`) and Vite (`:5173`), then run:
     - `python tests/test_e2e_frontend_flow.py` (role login, doc isolation, SSE streaming via Vite proxy)
     - `python tests/test_complete_e2e_suite.py`
     - `node test_ui_layering_suite.mjs` / `node test_reader_suite.mjs` in `frontend/`

## Data Hygiene Rules

- Never permanently alter seeded account passwords (`hr`, `engineering`, `finance`, `admin`, `demo_admin`). Always test destructive auth mutations on ephemeral users deleted in `finally:`, or restore snapshots cleanly.
- Clean up ephemeral rows in `refresh_tokens`, `users`, and `security_audit_logs` at test teardown.
- Do not publish credentials or internal API outputs in commits or documentation.
