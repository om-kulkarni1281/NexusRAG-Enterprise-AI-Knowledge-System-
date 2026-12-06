---
name: nexusrag-architecture
description: >-
  Detailed NexusRAG module map, RAG retrieval pipeline, auth/token_version/RLS
  internals, multi-agent workflow files, and Render Free Tier tuning constraints.
  Activate when modifying backend services, RAG logic, auth, DB models, or UI views.
---

# NexusRAG Architecture Reference

Load only the sections relevant to your task, then read targeted line ranges in the cited files.

## Backend Module Map (`backend/app/`)

- **Startup & State:** `main.py` (lifespan warmup + router registration), `config.py` (`Settings`), `state.py` (`limiter`, `RAG_SEMAPHORE_MAX=2`).
- **Auth & Security:**
  - `auth/password.py`: `pwdlib[bcrypt]` `hash_password` / `verify_password`.
  - `auth/jwt_handler.py`: `create_access_token`, `create_refresh_token` (`"tv"` claim), `decode_token`, `hash_token`.
  - `auth/rbac.py`: `ROLE_PERMISSIONS` (`hr`, `engineering`, `finance`), `get_allowed_collections`.
  - `api/dependencies.py`: `get_current_user` (Bearer/cookie extract, `is_token_revoked`, `tv == user.token_version`), `require_role`.
  - `api/routes/auth.py` + `services/auth_service.py` + `schemas/auth.py`: signup, login, refresh rotation, logout, `/me`, `change-password` (policy, CSRF origin check, per-user throttling, cookie clear).
  - `security/`: `guardrails.py`, `pii_scrubber.py` (single-pass regex), `token_blacklist.py` (JTI blacklist, login lockout, password-change throttling), `audit_logger.py` (`SecurityAuditLog` + 100-item ring buffer), `headers.py`.
- **Database (`db/`):**
  - `models.py`: `RoleEnum` (`hr`, `engineering`, `finance`, `admin`, `demo_admin`), `User` (incl. `password_changed_at`, `token_version`), `RefreshToken`, `Document`, `QueryLog`, `Feedback`, `SecurityAuditLog`, `EvalResult`.
  - `postgres.py`: `init_db()` (`AUTOCOMMIT` check `rls_tables == 7` and `user_cols == 4`), `get_db()`, `get_read_db()`.
- **RAG & Ingestion:**
  - `services/query_service.py`: greeting fast-path -> PII scrub -> guardrails -> RBAC -> semaphore -> `planner.decompose_query` -> `hybrid.hybrid_search` / `multi_hybrid_search` -> `reranker.rerank` -> `merge_contiguous_chunks` -> Gemini synthesis / SSE stream -> citation & output PII check -> async `QueryLog`.
  - `retrieval/`: `embedder.py` (`BAAI/bge-small-en-v1.5`, `OMP/TORCH_NUM_THREADS=1`), `dense.py` (`dense_search`, `dense_search_batch` via `query_batch_points`), `sparse.py` (`bm25s` CSC index), `hybrid.py` (`_RRF_K=60`), `planner.py`, `reranker.py` (RRF pass-through unless `ENABLE_RERANKER=true`).
  - `ingestion/pipeline.py`: persistent sync `QdrantClient`, cached collection check, `save_sparse_index(..., update_memory=True)`.
  - `generation/generator.py`: Google Gemini async + SSE streaming (`parse_answer_and_follow_ups`).
- **Enterprise Multi-Agent Workflows (`agents/`):**
  - Routes in `api/routes/agents.py`: `GET /api/v1/agents`, `POST /audit`, `/risk`, `/intelligence`, `/collaborate`, `/run`.
  - Workers: `compliance_agent.py`, `risk_agent.py`, `intelligence_agent.py`, `orchestrator.py` (runs Auditor + Risk in parallel via `asyncio.gather`, deduplicates sources, synthesizes `CollaborativeReport`), `models.py`.
- **Admin Governance:**
  - `admin.py` + `services/admin_service.py` (disk-first `get_document_file_bytes`, consolidated analytics SQL).
  - `knowledge_ops/` (`contradiction_radar.py`, `decay_scorer.py`, `demand_forecaster.py`, `health_index.py`, `policy_drafter.py`).
  - `observability/` (`drift_detector.py`, `eval_judge.py`, `eval_scheduler.py`, `langsmith_tracer.py`).

## Frontend Module Map (`frontend/src/`)

- **Routing & State:** `App.jsx` (lazy route chunks), `context/AuthContext.jsx` (`SESSION_USER_KEY = 'nexus_user_session'`), `context/ThemeContext.jsx`.
- **Services & Hooks:** `services/api.js` (Axios interceptor skipping refresh on `/auth/{login,signup,refresh,logout,change-password}` and guest empty sessions), `services/auth.js`, `services/documents.js` (bounded LRU cache + PDF prefetch; `clearDocumentCache()`), `services/agents.js`, `services/security.js`, `services/knowledgeOps.js`, `services/observability.js`, `services/comparison.js`, `hooks/useQuery.js` (SSE reader + cold-start error states).
- **UI Components:** `UserProfileMenu.jsx` -> `ChangePasswordModal.jsx` (portaled to `document.body`), `AgentSidecarModal.jsx`, `DocumentReaderModal.jsx` -> lazy `PdfViewer.jsx`, `AdminPage.jsx` -> lazy `AnalyticsTab`, `KnowledgeOpsTab`, `ObservabilityTab`, `SecurityAuditTab`.

## Deployment Constraints (Vercel + Render Free Tier)

- `Dockerfile` and `backend/Dockerfile` bake `BAAI/bge-small-en-v1.5` into `/app/.cache/huggingface` and enforce `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` under `--workers 1`.
- `frontend/vercel.json` rewrites `/api/:path*` to Render and SPA routes to `/index.html`.
- Render Free Tier sleeps after ~15 min inactivity and limits RAM to 512 MB: avoid eager ML imports at module top level, avoid duplicate DB round-trips, and use `get_read_db()` for read-only handlers.
