---
description: NexusRAG core architecture index, security invariants, and context-efficient development rules.
---

# NexusRAG Developer & Agent Guide

Concise project rules for working cleanly in `Enterprise-RAG` without redundant discovery or wasted context.
For deep module internals or verification runbooks, load the matching on-demand skill (`nexusrag-architecture` or `nexusrag-testing`) instead of scanning large files or duplicating `README.md`.

## 1. Architecture & Entry Points

- **Stack:** React 18 + Vite 6 + Tailwind CSS (`frontend/`) -> FastAPI 0.136 + Uvicorn (`backend/app/main.py`) -> PostgreSQL/Supabase (`SQLAlchemy 2.0 + asyncpg` w/ RLS) + Qdrant (`qdrant-client`) + `BM25s` + `BAAI/bge-small-en-v1.5` (`transformers` CPU) + Google Gemini (`google-genai`).
- **Backend entry:** `backend/app/main.py` (mounts `/health` and `/api/v1/*`: `auth`, `admin`, `query`, `ingest`, `documents`, `feedback`, `agents`, `observability`, `knowledge_ops`, `security`). Startup offloads `load_embedder()` and `_warmup_qdrant()` asynchronously.
- **Frontend entry:** `frontend/src/App.jsx` (lazy-loaded pages + guards: `/`, `/login`, `/signup`, `/admin`, `/admin-panel`, `/demo-admin`, `/chat`, `/hr`, `/engineering`, `/finance`, `/access-denied`). Vite dev proxy forwards `/api` to `http://localhost:8000`.
- **Database models & pooling:** `backend/app/db/models.py` (`User`, `RefreshToken`, `Document`, `QueryLog`, `Feedback`, `SecurityAuditLog`, `EvalResult`) and `backend/app/db/postgres.py` (`init_db()` fast-path `AUTOCOMMIT` check, `get_db()` writes, `get_read_db()` `AUTOCOMMIT` reads, `DB_POOL_SIZE=4`, `DB_MAX_OVERFLOW=4`).

## 2. Context & Token Efficiency Rules

1. **Locate before reading:** Search symbols with `rg -n` / `Select-String` first; read only targeted 30–150 line ranges (`StartLine`/`EndLine`).
2. **Do NOT read oversized files in full** unless rewriting them:
   - `frontend/src/pages/ChatPage.jsx` (1,190L), `LandingPage.jsx` (1,151L), `DocumentComparisonModal.jsx` (1,098L), `DocumentReaderModal.jsx` (915L), `AnalyticsTab.jsx` (757L), `AdminPage.jsx` (754L), `KnowledgeOpsTab.jsx` (641L), `MessageBubble.jsx` (631L), `admin_service.py` (619L), `ObservabilityTab.jsx` (617L), `SecurityAuditTab.jsx` (587L), `ChangePasswordModal.jsx` (564L), `AgentSidecarModal.jsx` (555L).
3. **Reuse this index & `backend/.env.example`:** Never read `README.md`, `.env`, or `.env.*` to rediscover project structure or variable names; never log or commit secrets, keys, passwords, or demo credentials.
4. **Minimize terminal churn & rebuilds:**
   - Do not run `vite build` after backend-only edits or non-code documentation changes.
   - Run targeted checks (Tier 1/2 in `nexusrag-testing`) during iteration; reserve full E2E/Playwright/Docker runs for pre-delivery verification of affected layers.
   - Do not duplicate identical instructions across parallel subagents or run overlapping suites concurrently.

## 3. Non-Negotiable Security & Preservation Constraints

- **RBAC & Vector Isolation:** `hr`, `engineering`, `finance` can access only their own department. `role_access` filtering MUST remain enforced inside Qdrant queries (`backend/app/retrieval/dense.py`) and BM25 (`sparse.py`). `demo_admin` gets read-only admin views while write endpoints remain gated.
- **PostgreSQL RLS:** All 7 public tables require `ROW LEVEL SECURITY` enabled (`postgres.py`, `scripts/apply_supabase_rls_security.py`).
- **Auth & Session Invalidation:** `User.token_version` (`"tv"` JWT claim) is verified in `get_current_user` (`dependencies.py`) and `rotate_refresh_token` (`auth_service.py`). Password changes (`POST /api/v1/auth/change-password`) verify `current_password`, enforce the >=12-char policy, bump `token_version`, delete all `RefreshToken` rows for the user, enforce per-user throttling + cookie CSRF `Origin`/`Referer` checks, clear cookies, and redirect to `/login`. Never accept client-supplied `user_id` or expose `hashed_password`.
- **Guardrails & PII:** Preserve `guardrails.py` prompt-injection filtering, `pii_scrubber.py` Luhn card/SSN/secret masking, `headers.py` CSP/anti-caching headers, and `audit_logger.py` logging without secrets.
- **Multi-Agent UI Disclosure Rule:** `frontend/src/components/AgentSidecarModal.jsx` footer status MUST display only `Specialist Agents Ready` (do not expose AI provider or model name in UI). Do not alter backend `GEMINI_MODEL` logic unless explicitly requested.
- **Render Free Tier 512 MB Limits:** Keep `RAG_SEMAPHORE_MAX=2`, `ENABLE_RERANKER=false` by default, raw `transformers` `AutoModel` (never re-add `sentence-transformers` or `torchvision`), `TORCH_NUM_THREADS=1`, offline HuggingFace cache in Dockerfiles, and never add fake keep-alive traffic to bypass Free Tier inactivity sleep.

## 4. Environment Variable Names (No Secret Values)

- **Backend:** `APP_ENV`, `CORS_ORIGIN`, `DATABASE_URL` (or `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`), `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `QDRANT_URL`, `QDRANT_API_KEY` (or `QDRANT_HOST`, `QDRANT_PORT`), `QDRANT_COLLECTION`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`, `JWT_REFRESH_TOKEN_EXPIRE_DAYS`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_TIMEOUT_SECONDS`, `RAG_SEMAPHORE_MAX`, `ENABLE_RERANKER`, `LANGCHAIN_TRACING_V2`, `LANGCHAIN_API_KEY`, `LANGCHAIN_PROJECT`, `LANGCHAIN_ENDPOINT`.
- **Frontend:** `VITE_API_BASE_URL` (defaults to `/api/v1`).

## 5. Fast Verification Commands

- **Backend Python compile check:** `python -m compileall -q backend/app` (use `backend\venv\Scripts\python.exe` on Windows).
- **Standalone backend tests (not pytest):** `python tests/<script>.py` from `backend/` (note `test_rbac.py` is currently an empty file).
- **Frontend build check (only when frontend changed):** `npm run build` in `frontend/` (on Windows if `node` is missing from `PATH`, use the Playwright bundled `node.exe` path if present).
- Load `nexusrag-testing` before running Playwright or live E2E suites.
