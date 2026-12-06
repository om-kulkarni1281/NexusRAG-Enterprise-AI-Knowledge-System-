# NexusRAG — Enterprise AI Knowledge System with Strict RBAC & Hybrid Search

<p align="center">
  <img src="docs/screenshots/landing-page.png" alt="NexusRAG Hero Banner" width="100%" style="border-radius: 12px; box-shadow: 0 12px 32px rgba(0,0,0,0.15);" />
</p>

<p align="center">
  <strong>Multi-Tenant Enterprise Retrieval-Augmented Generation (RAG) Platform with Vector-Layer RBAC, Hybrid Search, Specialist Multi-Agent Workflows, Session-Revoking Password Security, and Continuous PDF Citations.</strong>
</p>

<p align="center">
  <a href="https://nexus-rag-enterprise-ai-knowledge-s.vercel.app"><img src="https://img.shields.io/badge/Live_Frontend-Vercel-black?style=for-the-badge&logo=vercel" alt="Live Frontend" /></a>
  <a href="https://nexusrag-enterprise-ai-knowledge-system.onrender.com/health"><img src="https://img.shields.io/badge/API_Status-Render-46E3B7?style=for-the-badge&logo=render" alt="API Status" /></a>
  <a href="https://github.com/46501/NexusRAG-Enterprise-AI-Knowledge-System-"><img src="https://img.shields.io/badge/GitHub-Repository-181717?style=for-the-badge&logo=github" alt="Repository" /></a>
  <img src="https://img.shields.io/badge/FastAPI-0.136.0-009688?style=for-the-badge&logo=fastapi" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-18.3.1-61DAFB?style=for-the-badge&logo=react" alt="React" />
</p>

---

## Executive Summary

| Property | Implementation Details |
| :--- | :--- |
| **Live Frontend (Vercel)** | [nexus-rag-enterprise-ai-knowledge-s.vercel.app](https://nexus-rag-enterprise-ai-knowledge-s.vercel.app/) |
| **Production API (Render)** | [nexusrag-enterprise-ai-knowledge-system.onrender.com/health](https://nexusrag-enterprise-ai-knowledge-system.onrender.com/health) |
| **Relational Database** | PostgreSQL / Supabase (`asyncpg` + SQLAlchemy 2.0) with Row Level Security (`RLS`) enabled on all public tables |
| **Vector Database** | Qdrant Cloud / Qdrant (`rag_documents` collection, 384-dim cosine similarity with payload `role_access` filtering) |
| **Embeddings** | `BAAI/bge-small-en-v1.5` loaded via `transformers` `AutoModel` + CPU PyTorch (pre-baked offline in Docker, background-loaded on startup) |
| **Sparse Lexical Search** | `BM25s` in-process sparse CSC index paired with dense retrieval via Reciprocal Rank Fusion (`RRF`) |
| **Neural Reranker** | `cross-encoder/ms-marco-MiniLM-L-6-v2` (optional via `ENABLE_RERANKER=true`; defaults to `false` for 512 MB containers) |
| **LLM Engine** | Google Gemini via `google-genai` (configured through `GEMINI_MODEL`, default `gemini-3.5-flash-lite`) |

> [!NOTE]
> **Authentication & Access:** NexusRAG enforces JWT + HttpOnly cookie authentication across **HR**, **Engineering**, **Finance**, **System Admin**, and **Demo Admin** roles. Public demo credentials are intentionally omitted from this repository to protect account security and data isolation.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Key Features](#2-key-features)
3. [Screenshots & Demo](#3-screenshots--demo)
4. [System Architecture](#4-system-architecture)
5. [Technology Stack](#5-technology-stack)
6. [RAG Pipeline](#6-rag-pipeline)
7. [Authentication & Security Architecture](#7-authentication--security-architecture)
8. [Enterprise Multi-Agent Workflows](#8-enterprise-multi-agent-workflows)
9. [Performance Optimization & Benchmark Measurements](#9-performance-optimization--benchmark-measurements)
10. [Project Structure](#10-project-structure)
11. [Installation & Local Setup](#11-installation--local-setup)
12. [Environment Variables](#12-environment-variables)
13. [API Documentation](#13-api-documentation)
14. [Testing Instructions](#14-testing-instructions)
15. [Deployment Guide](#15-deployment-guide)
16. [Limitations & Future Improvements](#16-limitations--future-improvements)
17. [Author & Acknowledgements](#17-author--acknowledgements)

---

## 1. Project Overview

### The Problem
Enterprise knowledge bases hold sensitive policies across departments (HR leave rules, engineering runbooks and incident SLAs, finance expense guidelines). Keyword-only search misses semantic nuance, while naive RAG pipelines risk cross-department data leakage, ungrounded claims without verifiable source clauses, and weak session hygiene.

### How NexusRAG Solves It
NexusRAG is a decoupled full-stack RAG platform engineered for strict departmental isolation, verifiable citations, low-memory cloud execution, and defense-in-depth account security:
- **Vector-Layer & PostgreSQL Isolation:** Access filtering happens inside Qdrant query filters (`role_access`) before candidate scoring, alongside PostgreSQL Row Level Security (`RLS`) across all public tables.
- **Dual-Channel Hybrid Retrieval + RRF:** Combines `BAAI/bge-small-en-v1.5` semantic vectors with `BM25s` lexical search, batched multi-hop sub-query execution, contiguous chunk merging, and optional Cross-Encoder reranking.
- **Enterprise Multi-Agent Sidecar:** Runs structured compliance audits, risk assessments, policy intelligence extraction, and two-agent executive consensus workflows grounded strictly in authorized departmental documents.
- **End-to-End Session Security:** Supports dual Bearer/HttpOnly-cookie JWTs with `token_version` invalidation, persistent refresh token revocation across devices, self-service password rotation (`Change Password`), CSRF origin checks, brute-force throttling, AI prompt-injection guardrails, PII redaction, and security audit logging.

---

## 2. Key Features

- **Department-Isolated Hybrid Search:** Enforces strict department scoping (`hr`, `engineering`, `finance`, plus `admin`/`demo_admin` governance) at the Qdrant payload filter layer and API RBAC guards.
- **Streaming Answers & Interactive Citations:** Server-Sent Events (`SSE`) streaming from Google Gemini with `[1]`, `[2]` source anchors, follow-up suggestions, and an interactive **Grounding Verification Drawer**.
- **In-App PDF Reader & Chunk Inspector:** Continuous vertical PDF canvas rendering (`pdfjs-dist`), zoom and search controls, direct text extraction (`fulltext`), indexed vector chunk inspection (`chunks`), and cached file prefetching.
- **Side-by-Side Document Comparison:** Structured multi-document comparison workflows (`DocumentComparisonModal.jsx`).
- **Four Enterprise Multi-Agent Workflows:** **Compliance Auditor**, **Risk Assessor**, **Policy Intelligence**, and **Executive Council** (`AgentSidecarModal.jsx`), with clickable source clause citations.
- **Secure Change Password & Session Revocation:** Profile menu option available to every authenticated user (`admin`, `demo_admin`, `hr`, `engineering`, `finance`), enforcing password strength policies, common-password rejection, CSRF origin checks, per-user brute-force throttling, and immediate cross-device session invalidation via DB `token_version` + `refresh_tokens` cleanup.
- **Admin Governance Suite:** Four modular tabs — **Analytics** (query KPIs, department distribution, latency), **Knowledge Ops** (contradiction radar, decay scoring, demand forecasting, health index, AI policy drafting), **Observability** (drift detection, regression matrix, evaluation runner/scheduler), and **Security Forensics** (audit log filtering, manual account unlock, forced session revocation). Note: `demo_admin` permits read-only exploration of admin views while blocking administrative write mutations.
- **In-App Document Ingestion & Export:** Upload `.pdf`, `.txt`, and `.md` files (up to 20 MB) scoped by department with automatic ingestion sanitization, chunking, Qdrant indexing, and BM25 synchronization, plus conversation export (`ExportModal.jsx`).

---

## 3. Screenshots & Demo

### Landing Page & Department Overview
<p align="center">
  <img src="docs/screenshots/landing-page.png" alt="NexusRAG Landing Page" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Main Enterprise Workspace
Three-panel conversational layout with thread history, pinned departmental documents, command palette (`Ctrl+K`), profile controls (including **Change Password**), and theme switching.
<p align="center">
  <img src="docs/screenshots/workspace.png" alt="NexusRAG Main Workspace" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Grounded RAG Chat & Interactive Citations
<p align="center">
  <img src="docs/screenshots/chat-response.png" alt="Chat Response with Citations" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Grounding Verification Drawer
<p align="center">
  <img src="docs/screenshots/citation-drawer.png" alt="Citation Grounding Modal" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Continuous PDF Reader & Chunk Highlighting
<p align="center">
  <img src="docs/screenshots/pdf-reader.png" alt="PDF Document Reader" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

<p align="center">
  <img src="docs/screenshots/chunk-highlighting.png" alt="Chunk Highlighting View" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Multi-Document Comparison Matrix & Upload Pipeline
<p align="center">
  <img src="docs/screenshots/document-comparison.png" alt="Document Comparison Matrix" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

<p align="center">
  <img src="docs/screenshots/document-upload.png" alt="Document Upload Modal" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Admin Control Center & Security Forensic Console
<p align="center">
  <img src="docs/screenshots/admin-dashboard.png" alt="Admin Dashboard" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

<p align="center">
  <img src="docs/screenshots/analytics.png" alt="Security Forensic Console" width="90%" style="border-radius: 8px; border: 1px solid #e2e8f0;" />
</p>

### Mobile Responsive Layout
<p align="center">
  <img src="docs/screenshots/mobile-responsive.png" alt="Mobile Responsive View" width="380px" style="border-radius: 12px; border: 1px solid #e2e8f0;" />
</p>

---

## 4. System Architecture

```mermaid
flowchart TD
    subgraph ClientLayer ["Client Layer (React 18 + Vite)"]
        UI["Workspace UI\n(Landing, Login, Chat, Admin, ChangePasswordModal)"]
        Reader["Document Reader\n(Lazy PdfViewer + Fulltext + Vector Chunks)"]
        AgentsUI["Multi-Agent Workflows Modal\n(Compliance, Risk, Policy Intel, Executive Council)"]
    end

    subgraph SecurityGateway ["Security & API Gateway (FastAPI)"]
        Auth["Auth & Session Guard\n(JWT Bearer/HttpOnly Cookies, token_version, CSRF Origin Check)"]
        RBAC["Multi-Tenant RBAC\n(hr, engineering, finance, admin, demo_admin)"]
        Firewall["Guardrail Firewall & PII Scrubber\n(Prompt Injection + Luhn Card/SSN/Secret Redaction)"]
        Throttle["SlowAPI Rate Limits & Lockouts\n(Login Lockout + Per-User Password-Change Throttling)"]
    end

    subgraph RetrievalEngine ["Hybrid Retrieval Engine"]
        Planner["Query Planner\n(Sub-Query Decomposition + 1.8s Timeout Fallback)"]
        Dense["Dense Search / Batch Search\n(Qdrant Cloud + BAAI/bge-small-en-v1.5)\n[role_access Filter Enforced]"]
        Sparse["Sparse Search\n(In-Memory BM25s CSC Index)"]
        RRF["Reciprocal Rank Fusion (RRF)\n+ Optional MiniLM Cross-Encoder"]
    end

    subgraph SynthesisGovernance ["Generation, Agents & Governance"]
        Gemini["Google Gemini (`google-genai`)\nSSE Chat Streaming & Multi-Agent Orchestrator"]
        AdminOps["Knowledge Ops & Observability\n(Contradiction Radar, Decay, Drift, Evals)"]
        Audit["Security Audit Logger\n(`security_audit_logs` + In-Memory Ring Buffer)"]
    end

    subgraph StorageLayer ["Persistence Layer"]
        Postgres[("PostgreSQL / Supabase\n(7 RLS-Protected Public Tables)")]
        Qdrant[("Qdrant Cloud\n(384-dim Vectors + Metadata Payloads)")]
    end

    UI -->|HTTPS / SSE| Auth
    Reader -->|HTTPS Blob/JSON| Auth
    AgentsUI -->|HTTPS| Auth
    Auth --> RBAC --> Throttle --> Firewall
    Firewall --> Planner
    Planner --> Dense
    Planner --> Sparse
    Dense --> RRF
    Sparse --> RRF
    RRF --> Gemini
    Gemini -->|text/event-stream| UI
    Auth <-->|SQLAlchemy Async + AUTOCOMMIT Read Pool| Postgres
    AdminOps <--> Postgres
    Auth -.-> Audit
    Firewall -.-> Audit
    Audit --> Postgres
    Dense <-->|HTTPS REST| Qdrant
```

---

## 5. Technology Stack

Verified directly against [backend/requirements.txt](backend/requirements.txt) and [frontend/package.json](frontend/package.json):

| Layer | Technology | Version / Package | Architecture Role |
| :--- | :--- | :--- | :--- |
| **Frontend UI** | **React** | `^18.3.1` | Component UI, `AuthContext`, `ThemeContext`, portaled modals |
| **Routing** | **React Router** | `^6.28.0` | Route-level code splitting and department/admin guards |
| **Build Tool** | **Vite** | `^6.0.5` (`6.4.2` resolved) | Dev proxy (`/api -> localhost:8000`) & manual Rollup chunking |
| **Styling** | **Tailwind CSS** | `^3.4.16` | Dark/light design system and responsive layouts |
| **PDF Viewer** | **PDF.js (`pdfjs-dist`)** | `^6.5.438` | Continuous vertical canvas PDF rendering and text extraction |
| **HTTP Client** | **Axios** | `^1.7.9` | 15s request timeout and deduplicated cookie token refresh interceptor |
| **API Framework** | **FastAPI** | `0.136.0` | Async Python REST & SSE streaming API |
| **ASGI Server** | **Uvicorn** | `0.44.0` (`[standard]`) | Single-worker async HTTP server for containerized deployment |
| **Validation** | **Pydantic & pydantic-settings** | `2.13.2` / `2.13.1` | Request/response schemas, email validation, env settings |
| **ORM & Drivers** | **SQLAlchemy + asyncpg + psycopg2** | `2.0.49` / `0.31.0` / `2.9.11` | Async pooled runtime queries + sync CLI scripts + Alembic (`1.18.4`) |
| **Vector Store** | **qdrant-client** | `1.17.1` | `AsyncQdrantClient` (`prefer_grpc=False`) + `query_batch_points` |
| **Embeddings** | **Transformers + PyTorch CPU** | `4.49.0` / `2.11.0+cpu` | `BAAI/bge-small-en-v1.5` 384-dim dense embeddings (no `sentence-transformers` overhead) |
| **Sparse Search** | **bm25s** | `0.3.3` | Fast sparse CSC lexical scoring |
| **PDF Ingestion/Export** | **pdfplumber + fpdf2** | `0.11.9` / `2.9.0` | PDF text extraction and lazy-loaded PDF fallback generation |
| **LLM SDK** | **google-genai** | `2.34.0` | Async Gemini generation and SSE streaming (`gemini-3.5-flash-lite` / configurable) |
| **Auth & Hashing** | **python-jose + pwdlib[bcrypt]** | `3.3.0` / `0.3.0` | HS256 JWT signing and bcrypt password hashing |
| **Rate Limiting** | **SlowAPI** | `0.1.9` | Per-IP rate limits paired with `RAG_SEMAPHORE_MAX` concurrency gate |
| **Browser QA** | **Playwright** | `^1.64.1` | Headless Chromium UI layering, PDF reader, and E2E auth checks |

---

## 6. RAG Pipeline

Every query submitted to `POST /api/v1/query` passes through a controlled pipeline in `backend/app/services/query_service.py`:

1. **Greeting Fast-Path:** Conversational greetings bypass retrieval and return a brief department-prompting reply.
2. **Inbound PII Scrubbing & Guardrails Firewall:** Masks payment cards (Luhn-validated), SSNs, and leaked secret tokens (`pii_scrubber.py`), then evaluates the query for prompt injection, prompt exfiltration, or adversarial delimiters (`guardrails.py`).
3. **RBAC Role Resolution & Optional Document Scoping:** Maps the authenticated user's JWT role to `allowed_roles` (`hr`, `engineering`, `finance`) via `rbac.py` and verifies `focus_doc` department ownership when specified.
4. **Concurrency Gate & Query Planning:** Acquires `_state.get_semaphore()` (default max `2` concurrent RAG runs on low-RAM instances) and runs query decomposition (`decompose_query`, capped with timeout fallback to rule-based splitting).
5. **Concurrent / Batched Hybrid Retrieval (`hybrid.py`):**
   - Single query: runs `dense_search` (Qdrant async REST + `BAAI/bge-small-en-v1.5`) concurrently with in-memory `sparse_search` (`BM25s`).
   - Multi-hop sub-queries: runs `multi_hybrid_search` using batched embedding (`embed`) + `dense_search_batch` (`query_batch_points` in one Qdrant HTTP call) alongside sparse lexical retrieval.
   - All Qdrant and BM25 queries filter strictly on `role_access in allowed_roles` (and optional `source == focus_doc`).
6. **Reciprocal Rank Fusion (`RRF`) & Optional Reranking:** Combines dense and sparse ranks via `1 / (60 + rank + 1)` (`_RRF_K = 60`). When `ENABLE_RERANKER=true`, `rerank()` lazy-loads `cross-encoder/ms-marco-MiniLM-L-6-v2`; otherwise (default on Render Free Tier), it executes a zero-extra-RAM RRF score pass-through and normalizes confidence scores.
7. **Contiguous Chunk Expansion:** `merge_contiguous_chunks()` merges adjacent chunks from the same document to keep policy lists and tables intact.
8. **Grounded Synthesis, Citation Verification & SSE Streaming:** Gemini generates answers citing `[1]`, `[2]` along with `---FOLLOW_UPS---`. Post-checks clear sources/confidence if no citations are emitted, scrub any residual PII from output streams/sources (`scrub_stream` / `scrub_answer`), and persist anonymized telemetry to `query_logs`.

---

## 7. Authentication & Security Architecture

### Dual-Transport JWT & Token Versioning
- **Authentication Tokens (`jwt_handler.py`, `routes/auth.py`):** Issues HS256 `access_token` (`60` min default) and `refresh_token` (`7` days default), returned both in response JSON and `HttpOnly`, `SameSite=Lax` cookies (`Secure` enforced in HTTPS `production`).
- **Persistent Token Versioning (`token_version` / `"tv"` claim):** Both access and refresh JWTs embed `"tv": user.token_version`. `get_current_user()` (`dependencies.py`) and `rotate_refresh_token()` (`auth_service.py`) reject any token whose `"tv"` claim does not match the user's current database `token_version`.
- **Single-Use Refresh Token Rotation:** Refresh tokens are SHA-256 hashed (`refresh_tokens` table) and deleted upon rotation.

### Secure Change Password Flow (All Authenticated Roles)
Available from the top-right **User Profile Menu** (placed directly below Appearance theme controls and above workspace/admin navigation actions) for `admin`, `demo_admin`, `hr`, `engineering`, and `finance` users:
- **Accessible Modal (`ChangePasswordModal.jsx`):** Portaled to `document.body` (`role="dialog"`, `aria-modal="true"`) with Current Password, New Password, and Confirm New Password fields, per-field show/hide visibility toggles, live password-strength meter, requirement checklist, loading indicator, and error alerts. Passwords are never logged or persisted in client storage.
- **Strict Password Policy (Enforced Client- & Server-Side):**
  - Minimum **12 characters** (maximum 128).
  - Must include uppercase, lowercase, numeric digit, and special character.
  - Must differ from `current_password`.
  - Rejects 4+ consecutive repeated characters (case-insensitive), account email username substrings (length >= 4), and commonly used/compromised passwords (with leetspeak normalization).
- **Transaction & Cross-Device Session Invalidation (`POST /api/v1/auth/change-password`):**
  1. Identifies the user strictly from `Depends(get_current_user)` (never from any client-supplied `user_id`).
  2. Verifies `current_password` against `user.hashed_password` using `pwdlib` bcrypt.
  3. Inside a locked DB transaction, updates `hashed_password`, records `password_changed_at`, increments `token_version`, and deletes **all** `RefreshToken` rows for that user across all devices.
  4. Blacklists the active access token's `jti` immediately (`revoke_token`), clears `access_token` and `refresh_token` cookies, clears frontend `sessionStorage` (`nexus_user_session`) and cached documents (`clearDocumentCache()`), and redirects to `/login` displaying: *"Password changed successfully. Please log in again with your new password."*

### Brute-Force Protection, CSRF, RBAC, RLS & Audit Logging
- **Login Lockout (`token_blacklist.py`):** 5 failed login attempts within 10 minutes (`ATTEMPT_WINDOW_SECONDS = 600`) lock the account for 15 minutes (`HTTP 429 Too Many Requests` with `Retry-After`). Administrators can inspect and unlock accounts via `/api/v1/admin/security/unlock-account`.
- **Password-Change Throttling:** 5 failed current-password verifications trigger a 15-minute per-user password-change lockout (`HTTP 429`), alongside SlowAPI endpoint throttling (`@limiter.limit("60/minute")`).
- **CSRF Origin/Referer Verification:** Cookie-authenticated `POST /api/v1/auth/change-password` requests validate `Origin` / `Referer` headers against `CORS_ORIGIN`, request host, and localhost (`_verify_csrf_origin`), rejecting untrusted origins with `403 Forbidden`; frontend requests also send `X-Requested-With: XMLHttpRequest`.
- **PostgreSQL / Supabase Row Level Security (RLS):** `init_db()` and `scripts/apply_supabase_rls_security.py` enable RLS across all 7 public tables (`users`, `refresh_tokens`, `documents`, `query_logs`, `feedbacks`, `security_audit_logs`, `eval_results`), revoke table access from Supabase PostgREST `anon`/`authenticated` roles, and restrict direct DB policies to `service_role`.
- **Security Audit Forensics (`audit_logger.py`):** Persists security events (`PROMPT_INJECTION_BLOCKED`, `PII_REDACTED`, `UNAUTHORIZED_ACCESS_403`, `ACCOUNT_LOCKED`, `FAILED_LOGIN`, `TOKEN_REVOKED`, `ACCOUNT_UNLOCKED`, `USER_DEACTIVATED`, `PASSWORD_CHANGED`, `PASSWORD_CHANGE_FAILED`) into `security_audit_logs` plus an in-memory 100-event ring buffer, never storing plaintext passwords or hashes.
- **HTTP Security Headers (`headers.py`):** Applies `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Content-Security-Policy` (`frame-ancestors 'self'`), `Referrer-Policy`, `Permissions-Policy`, `Strict-Transport-Security`, and `Cache-Control: no-store` on `/auth/*` and `/admin/*`.

---

## 8. Enterprise Multi-Agent Workflows

Implemented in `backend/app/agents/` and exposed via `AgentSidecarModal.jsx` and `/api/v1/agents/*`, all four workflows inherit strict RBAC and `focus_doc` isolation before synthesizing structured JSON reports with clickable source clause citations:

1. **Compliance Auditor (`/api/v1/agents/audit` -> `compliance_agent.py`):**
   Audits proposed employee actions or expenditures against corporate policy rules, returning a `ComplianceVerdict` (`COMPLIANT`, `CONDITIONAL`, `VIOLATION`, `INDETERMINATE`), rule-by-rule `PASS`/`WARN`/`FAIL` checks, required approvals, remediation steps, and grounded citations.
2. **Risk Assessor (`/api/v1/agents/risk` -> `risk_agent.py`):**
   Evaluates regulatory exposure, contractual liabilities, SLA breach hazards, and conflicting policy clauses, producing a `RiskLevel` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), categorized risk vectors, cross-policy conflicts, and mitigation strategies.
3. **Policy Intelligence (`/api/v1/agents/intelligence` -> `intelligence_agent.py`):**
   Analyzes departmental documents to extract executive takeaways, a role-based enforcement/obligation matrix (with thresholds/timelines), detected policy gaps, and recommended revisions.
4. **Executive Council (`/api/v1/agents/collaborate` -> `orchestrator.py`):**
   Orchestrates the **Compliance Auditor** and **Risk Assessor** concurrently (`asyncio.gather`), deduplicates cited clauses across both agents, and synthesizes a unified leadership determination (`CollaborativeReport`) with unanimous recommendations.

> [!NOTE]
> By design (commit `7c1d346`), the Multi-Agent Workflows modal status indicator displays only **`Specialist Agents Ready`** without exposing underlying AI provider or model identifiers in the UI. Backend model configuration (`GEMINI_MODEL`) and agent execution logic remain unchanged.

---

## 9. Performance Optimization & Benchmark Measurements

Recent full-stack optimization work (commit `b8ac46d`, building on container memory tuning in `1e36f52`, `1b82f18`, and `847bee6`) specifically targeted cold-tier responsiveness and 512 MB RAM efficiency on Render's Free Tier:

### Implemented Optimizations
- **Backend Startup & Model Memory:**
  - Replaced `sentence-transformers` with raw `transformers` `AutoModel` + `AutoTokenizer` for `BAAI/bge-small-en-v1.5`, pre-baked weights offline into the Docker image, and restricted CPU threads (`OMP_NUM_THREADS=1`, `TORCH_NUM_THREADS=1`) plus `MALLOC_ARENA_MAX=2` and periodic `malloc_trim` every 10 `/health` checks.
  - Deferred `torch` and `transformers` imports inside `load_embedder()` (protected by `threading.Lock()`) and `get_reranker()`.
  - Offloaded `load_embedder()` and `_warmup_qdrant()` to background lifespan tasks so `/health` responds immediately upon port bind.
- **Database & API Efficiency:**
  - Added single-query `AUTOCOMMIT` fast-path schema + RLS verification inside `init_db()` (`postgres.py`), tuned connection pool (`DB_POOL_SIZE=4`, `DB_MAX_OVERFLOW=4`, `pool_recycle=90`, `pool_pre_ping=False`), and added lightweight `get_read_db()` `AUTOCOMMIT` sessions for read-only routes and `get_current_user`.
  - Consolidated `get_admin_analytics` (from 18 sequential DB queries down to 8), `get_security_summary` (from 5 queries into 1 grouped SQL query), combined feedback totals, and eliminated redundant `COUNT(*)` calls when page 1 already contains all rows.
  - Enabled disk-first PDF/document byte serving (`get_document_file_bytes`), pooled sync Qdrant ingestion with in-memory BM25 synchronization (`save_sparse_index(..., update_memory=True)`), concurrent Knowledge Ops contradiction scanning via `asyncio.gather()`, and single-round-trip `user` hydration in `/auth/login`.
- **RAG & Frontend Performance:**
  - Added batched multi-hop search (`multi_hybrid_search` + Qdrant `query_batch_points`), disabled `tqdm` progress bars in `sparse.py`, and compiled single-pass `.sub()` regex callbacks in `pii_scrubber.py`.
  - Split routes and heavy views with `React.lazy` + `Suspense` (4 Admin tabs, `DocumentReaderModal`, `CitationDrawer`, `PdfViewer`, dynamic `pdfjs-dist` import) plus manual Vite vendor chunks (`vendor-react`, `vendor-pdf`, `vendor-markdown`).
  - Eliminated cold `/login` `401` refresh retries (`api.js`), deduplicated refresh promises, prefetched route chunks on login submit, added bounded LRU document caching + hover/parallel PDF prefetching (`documents.js`), memoized `MessageBubble.jsx`, and debounced `SecurityAuditTab` searches (`250ms`).

### Verified Benchmark Measurements (Before vs. After)

> [!IMPORTANT]
> The figures below are **measured benchmark results** recorded during controlled local optimization verification against our remote Supabase PostgreSQL and Qdrant Cloud test environment prior to and following commit `b8ac46d`. They are **not guaranteed production timings**, as real-world latency depends on WAN distance, upstream Gemini response variance, and Render Free Tier CPU/sleep state.

| Metric | Baseline (Before) | Optimized (After) | Measured Change |
|---|---:|---:|---:|
| Backend `app.main` import time | `21,637.9 ms` | `5,691.6 ms` | **3.80x faster** (`embedder` import: `11,801.2 ms` -> `4.9 ms`) |
| `init_db()` (Supabase schema + RLS) | `10,734.0 ms` | `3,651.1 ms` | **2.94x faster** |
| Local `/health` readiness after Uvicorn launch | `23,094 ms` | `649 ms` | **35.6x faster** port bind (embedder loads asynchronously) |
| `GET /api/v1/auth/me` | `1,786 ms` | `431 ms` | **4.14x faster** |
| `GET /api/v1/documents` (8 docs) | `3,586 ms` | `913 ms` | **3.93x faster** |
| `GET /api/v1/documents/{pdf}/file` | `2,546 ms` | `771 ms` | **3.30x faster** |
| `GET /api/v1/documents/{pdf}/content` | `2,765 ms` | `1,727 ms` | **1.60x faster** |
| `GET /api/v1/admin/analytics` | `8,906 ms` | `3,316 ms` | **2.69x faster** |
| `GET /api/v1/admin/documents` | `2,178 ms` | `941 ms` | **2.31x faster** |
| `GET /api/v1/admin/users` | `1,828 ms` | `806 ms` | **2.27x faster** |
| `GET /api/v1/admin/feedbacks?status=unresolved` | `2,639 ms` | `1,275 ms` | **2.07x faster** |
| `GET /api/v1/admin/security/summary` | `3,479 ms` | `907 ms` | **3.84x faster** |
| `GET /api/v1/admin/security/logs` | `2,470 ms` | `1,335 ms` | **1.85x faster** |
| `GET /api/v1/admin/observability/overview` | `3,471 ms` | `2,942 ms` | **1.18x faster** |
| `POST /api/v1/auth/login` (HR / Admin) | `4,027 ms` / `4,225 ms` | `3,780 ms` / `2,570 ms` | Up to **1.64x faster** |
| `POST /api/v1/query` SSE warm (TTFT / Total) | `3,582 ms` / `3,753 ms` | `2,990 ms` / `3,096 ms` | **1.20x / 1.21x faster** |
| Multi-hop `hybrid_search` (2 sub-queries, warm) | `1,268.2 ms` | `473.2 ms` (`multi_hybrid_search`) | **2.68x faster** |
| `AdminPage` Vite JS chunk size | `110.08 kB` (`21.49 kB` gz) | `23.17 kB` (`6.15 kB` gz) | **78.9% smaller** (tabs & PDF chunks split out) |
| `DocumentReaderModal` Vite JS chunk size | `32.78 kB` (`8.93 kB` gz) | `23.82 kB` (`6.89 kB` gz) | `PdfViewer` (`10.12 kB`) + `vendor-pdf` (`491.67 kB`) deferred |
| Cold `/login` 401 network waterfall count | `2` (`/auth/me`, `/auth/refresh`) | `1` (`/auth/me`) | **50% fewer initial 401s** |
| Browser login submit -> `/chat` + docs ready | `7,092 ms` | `3,708 ms` | **1.91x faster** |
| Browser click PDF Read -> Canvas paint | `6,766 ms` | `3,723 ms` | **1.82x faster** |
| Browser Admin login -> `/admin-panel` ready | `4,704 ms` | `2,137 ms` | **2.20x faster** |

> **Render Free Tier Cold-Start Distinction:** These optimizations reduce application initialization and database overhead, **but do not eliminate Render Free Tier cold starts**. Render spins down free web services after ~15 minutes of inactivity; waking an idle instance still incurs container boot delay plus background CPU weight loading (~17.5s locally; longer on Render's throttled free vCPU).

---

## 10. Project Structure

```text
NexusRAG-Enterprise-AI-Knowledge-System-/
├── Dockerfile                           # Root Render deployment Dockerfile (pre-bakes BGE-small offline)
├── README.md
├── backend/
│   ├── Dockerfile                       # Backend container build
│   ├── docker-compose.yml               # Local multi-service stack (fastapi, postgres:16-alpine, qdrant)
│   ├── requirements.txt                 # Pinned Python dependencies (FastAPI, SQLAlchemy, Qdrant, Torch CPU, Google GenAI)
│   ├── .env.example                     # Non-sensitive backend environment template
│   ├── app/
│   │   ├── main.py                      # FastAPI app, CORS, SecurityHeadersMiddleware, background lifespan warmup
│   │   ├── config.py                    # Pydantic v2 Settings and environment parsing
│   │   ├── state.py                     # SlowAPI Limiter and RAG_SEMAPHORE_MAX concurrency gate
│   │   ├── agents/                      # compliance_agent, risk_agent, intelligence_agent, orchestrator, models
│   │   ├── api/
│   │   │   ├── dependencies.py          # get_current_user (JWT/cookie, blacklist, token_version check), require_role
│   │   │   └── routes/                  # auth, query, documents, ingest, feedback, agents, admin, knowledge_ops, observability, security, health
│   │   ├── auth/                        # jwt_handler (tv claim), password (pwdlib bcrypt), rbac
│   │   ├── db/                          # models (User w/ token_version, RefreshToken, Document, QueryLog, Feedback, SecurityAuditLog, EvalResult), postgres
│   │   ├── generation/                  # generator.py (Google Gemini async & SSE generation)
│   │   ├── ingestion/                   # chunker, loader, metadata, pipeline (pooled Qdrant + BM25 sync)
│   │   ├── knowledge_ops/               # contradiction_radar, decay_scorer, demand_forecaster, health_index, policy_drafter
│   │   ├── observability/               # drift_detector, eval_judge, eval_scheduler, langsmith_tracer
│   │   ├── retrieval/                   # embedder, dense (incl. dense_search_batch), sparse (BM25s), hybrid, planner, reranker
│   │   ├── schemas/                     # auth (incl. ChangePasswordRequest/Response), admin, query, feedback
│   │   ├── security/                    # guardrails, pii_scrubber, token_blacklist (incl. pwd-change lockout), audit_logger, headers
│   │   └── services/                    # auth_service, query_service, admin_service, ingestion_service
│   ├── data/                            # Seed department corpus (hr/, engineering/, finance/) and bm25_index/
│   ├── eval/                            # Offline RAG evaluation runner & datasets
│   ├── scripts/                         # create_user.py, run_ingestion.py, apply_supabase_rls_security.py, migrate_users.py, rebuild_index.py, seed_pdf_documents.py, verify_auth_system.py
│   └── tests/                           # Standalone verification suites (incl. test_change_password.py, test_complete_e2e_suite.py, etc.)
├── frontend/
│   ├── package.json                     # React 18, Vite 6, Tailwind CSS 3, pdfjs-dist 6, Playwright
│   ├── vercel.json                      # Vercel SPA fallback and /api proxy rewrite
│   ├── vite.config.js                   # Manual Rollup chunking and dev proxy
│   ├── test_reader_suite.mjs            # Playwright PDF reader & highlight test suite
│   ├── test_ui_layering_suite.mjs       # Playwright UI layering & multi-viewport test suite
│   └── src/
│       ├── App.jsx                      # Lazy-loaded routes and RBAC route guards
│       ├── components/                  # AgentSidecarModal, ChangePasswordModal, UserProfileMenu, DocumentReaderModal, PdfViewer, CitationDrawer, DocumentComparisonModal, DocumentUploadModal, ExportModal, CommandPalette, MessageBubble, AnalyticsTab, KnowledgeOpsTab, ObservabilityTab, SecurityAuditTab, ...
│       ├── context/                     # AuthContext, ThemeContext
│       ├── hooks/                       # useQuery (SSE streaming & cold-start error handling)
│       ├── pages/                       # LandingPage, LoginPage, SignupPage, AdminLoginPage, AdminPage, ChatPage, AccessDeniedPage
│       └── services/                    # api, auth, agents, documents (LRU cache + prefetch), comparison, feedback, knowledgeOps, observability, security, threads, autocomplete
└── docs/
    └── screenshots/                     # Showcase screenshots embedded above
```

---

## 11. Installation & Local Setup

### Prerequisites
- **Python:** `3.11+`
- **Node.js:** `18+` (verified with Node `v24` & Vite `6.4.2`)
- **Google Gemini API Key:** From [Google AI Studio](https://aistudio.google.com/)
- **PostgreSQL 15+ / Supabase** and **Qdrant** (local Docker via `backend/docker-compose.yml` or Qdrant Cloud)

### Step 1: Clone the Repository
```bash
git clone https://github.com/46501/NexusRAG-Enterprise-AI-Knowledge-System-.git
cd NexusRAG-Enterprise-AI-Knowledge-System-
```

### Step 2: Configure Environment
```bash
cp backend/.env.example backend/.env
```
Populate `backend/.env` with your own local/cloud credentials and generate a strong `JWT_SECRET_KEY` (e.g., `openssl rand -hex 32`).

### Step 3: Install & Start the Backend
```bash
cd backend
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Health endpoint: `http://127.0.0.1:8000/health`
- Swagger UI (only when `APP_ENV=development`): `http://127.0.0.1:8000/docs`

### Step 4: Create Users & Ingest Seed Documents (Optional)
```bash
# Run from backend/ with venv active (passwords should meet >=12-char strong policy for workspace password hygiene)
python scripts/create_user.py --email hr_user@example.com --password "<your-strong-password>" --role hr
python scripts/create_user.py --email eng_user@example.com --password "<your-strong-password>" --role engineering
python scripts/create_user.py --email fin_user@example.com --password "<your-strong-password>" --role finance
python scripts/create_user.py --email admin_user@example.com --password "<your-strong-password>" --role admin

# Ingest department document sets
python scripts/run_ingestion.py --department hr --dir data/hr/
python scripts/run_ingestion.py --department engineering --dir data/engineering/
python scripts/run_ingestion.py --department finance --dir data/finance/

# Apply PostgreSQL/Supabase RLS hardening policies if deploying to Supabase
python scripts/apply_supabase_rls_security.py
```

### Step 5: Install & Start the Frontend
In a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Navigate to `http://localhost:5173`. Vite proxies `/api/*` requests to `http://localhost:8000`.

---

## 12. Environment Variables

> [!IMPORTANT]
> Never commit real `.env` files, API keys, database passwords, or JWT signing keys. Configure production secrets via your platform's encrypted environment dashboard.

### Backend (`backend/.env` — verified from `config.py`, `state.py`, `postgres.py`, `reranker.py`, `.env.example`)

| Variable | Description | Example / Default |
| :--- | :--- | :--- |
| `APP_ENV` | Runtime mode (`development` enables Swagger `/docs` and SQL echo; `production` enforces `Secure` cookies over HTTPS) | `development` or `production` |
| `CORS_ORIGIN` | Comma-separated allowed CORS & CSRF origins | `http://localhost:5173,https://your-app.vercel.app` |
| `DATABASE_URL` | Full PostgreSQL URI (auto-rewrites `postgres://`/`postgresql://` to `postgresql+asyncpg://`) | `postgresql+asyncpg://<user>:<password>@<host>:5432/<db>` |
| `POSTGRES_USER` | PostgreSQL username (fallback if `DATABASE_URL` unset) | `rag_user` |
| `POSTGRES_PASSWORD` | PostgreSQL password (fallback if `DATABASE_URL` unset) | `<your-db-password>` |
| `POSTGRES_HOST` | PostgreSQL hostname (fallback if `DATABASE_URL` unset) | `localhost` |
| `POSTGRES_PORT` | PostgreSQL port | `5432` |
| `POSTGRES_DB` | PostgreSQL database name | `rag_db` |
| `DB_POOL_SIZE` | SQLAlchemy async pool size (`postgres.py`) | `4` |
| `DB_MAX_OVERFLOW` | SQLAlchemy max overflow connections (`postgres.py`) | `4` |
| `QDRANT_URL` | Qdrant Cloud HTTPS endpoint (takes precedence over host/port if set) | `https://your-cluster.qdrant.io` |
| `QDRANT_API_KEY` | Qdrant Cloud API key | `<your-qdrant-api-key>` |
| `QDRANT_HOST` | Qdrant host for self-hosted deployments | `localhost` or `qdrant` |
| `QDRANT_PORT` | Qdrant port for self-hosted deployments | `6333` |
| `QDRANT_COLLECTION` | Vector collection name | `rag_documents` |
| `JWT_SECRET_KEY` | Secret signing key for HS256 JWTs | `<generate-via-openssl-rand-hex-32>` |
| `JWT_ALGORITHM` | JWT algorithm | `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime in minutes | `60` |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token lifetime in days | `7` |
| `GEMINI_API_KEY` | Google Gemini API key | `<your-gemini-api-key>` |
| `GEMINI_MODEL` | Gemini model identifier | `gemini-3.5-flash-lite` |
| `GEMINI_TIMEOUT_SECONDS` | Timeout in seconds for Gemini requests | `30` |
| `OPENAI_API_KEY` | Optional OpenAI API key | `""` |
| `OPENAI_MODEL` | Optional OpenAI model identifier | `gpt-4o-mini` |
| `OPENAI_TIMEOUT_SECONDS` | Timeout in seconds for OpenAI requests | `30` |
| `RAG_SEMAPHORE_MAX` | Max concurrent RAG generation pipelines (`state.py`) | `2` |
| `ENABLE_RERANKER` | Enables `ms-marco-MiniLM-L-6-v2` Cross-Encoder (`reranker.py`) | `false` |
| `LANGCHAIN_TRACING_V2` | Enable LangSmith tracing (only active in `production` with API key) | `false` |
| `LANGCHAIN_API_KEY` | Optional LangSmith API key | `""` |
| `LANGCHAIN_PROJECT` | LangSmith project identifier | `rag-enterprise` |
| `LANGCHAIN_ENDPOINT` | LangSmith ingest endpoint | `https://api.smith.langchain.com` |
| `TRAEFIK_EMAIL` | Contact email placeholder in `.env.example` | `your_email@example.com` |

### Frontend (`frontend/.env`)

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Base URL used by Axios, comparison service, and SSE query stream | `/api/v1` (local proxy & Vercel rewrite) or `https://<your-api>.onrender.com/api/v1` |

---

## 13. API Documentation

All API routers (except `/health`) are mounted under `/api/v1` (with `/auth` also mounted at root for backwards compatibility):

| Group | Method & Path | Access | Description |
| :--- | :--- | :--- | :--- |
| **Health** | `GET /health` | Public | Liveness check + periodic `malloc_trim` memory reclamation |
| **Auth** | `POST /api/v1/auth/signup` | Public (`hr`, `eng`, `fin`) | Register department user (rejects admin privilege escalation) |
| **Auth** | `POST /api/v1/auth/login` | Public | Authenticate credentials, issue JWT + HttpOnly cookies + `user` |
| **Auth** | `POST /api/v1/auth/refresh` | Cookie / Refresh Token | Rotate single-use refresh token (checks `token_version`) |
| **Auth** | `POST /api/v1/auth/logout` | Authenticated | Revoke JTI access token, delete refresh token, clear cookies |
| **Auth** | `GET /api/v1/auth/me` | Authenticated | Return authenticated user profile |
| **Auth** | `POST /api/v1/auth/change-password` | Authenticated (All Roles) | Verify current password, update hash, bump `token_version`, revoke all DB refresh tokens, clear cookies |
| **RAG Query** | `POST /api/v1/query` | Authenticated | Hybrid RAG (`stream=true` SSE or JSON) scoped by RBAC & optional `focus_doc` |
| **Documents** | `GET /api/v1/documents`, `GET /api/v1/documents/{department}` | Authenticated | List authorized department documents |
| **Documents** | `GET /api/v1/documents/{document_id}/file` (or `/pdf`) | Authenticated | Stream original PDF/text file with RBAC enforcement |
| **Documents** | `GET /api/v1/documents/{document_id}/content` | Authenticated | Fetch extracted document chunks & full text metadata |
| **Ingestion** | `POST /api/v1/ingest` | Authenticated | Upload `.pdf`/`.txt`/`.md` (<= 20 MB), chunk, embed, index Qdrant + BM25 |
| **Feedback** | `POST /api/v1/feedback` | Authenticated | Submit positive/negative answer feedback |
| **Agents** | `GET /api/v1/agents` | Authenticated | List the 4 specialist enterprise agent personas |
| **Agents** | `POST /api/v1/agents/audit`, `/risk`, `/intelligence`, `/collaborate`, `/run` | Authenticated | Execute RBAC-scoped specialist workflows & executive council collaboration |
| **Admin** | `GET/DELETE /api/v1/admin/documents*`, `GET/PATCH /api/v1/admin/users*`, `GET/PATCH /api/v1/admin/feedbacks*`, `GET /api/v1/admin/analytics`, `GET/POST /api/v1/admin/eval/*` | `admin` / `demo_admin` (writes gated) | Workspace management, analytics, feedback triage, and RAG evals |
| **Knowledge Ops** | `GET /api/v1/admin/knowledge-ops/overview`, `/freshness`, `/forecast`, `/health-index`, `POST /contradictions/scan`, `/draft`, `/draft/publish` | `admin` / `demo_admin` (writes gated) | Contradiction scanning, document decay, demand forecasting, policy drafting |
| **Observability** | `GET /api/v1/admin/observability/overview`, `/drift`, `/regression`, `/eval/status`, `POST /eval/run`, `/eval/schedule` | `admin` / `demo_admin` (writes gated) | Telemetry drift detection, regression matrix, scheduled evals |
| **Security Admin** | `GET /api/v1/admin/security/summary`, `/logs`, `POST /unlock-account`, `/revoke-user-sessions` | `admin` / `demo_admin` (writes gated) | Security audit metrics, filtered SIEM logs, unlock, forced revocation |

---

## 14. Testing Instructions

Backend test suites in `backend/tests/` are standalone Python scripts executed with your backend virtual environment active, and Playwright browser tests live in `frontend/`.

### Backend Security & Change-Password Suites
*(Can be run directly via FastAPI `ASGITransport` against your configured DB — ephemeral test rows are cleaned up automatically.)*
```bash
cd backend
python tests/test_change_password.py
python tests/test_token_blacklist.py
python tests/test_security_audit_logger.py
python tests/test_security_headers.py
python tests/test_guardrails.py
python tests/test_pii_scrubber.py
python tests/test_tier1_nextgen_rag.py
python tests/test_tier2_multi_agent.py
python tests/test_tier3_observability.py
python tests/test_tier4_knowledge_ops.py
```

### Live Full-Stack & Frontend Verification Suites
Start the backend (`uvicorn app.main:app --host 127.0.0.1 --port 8000`) and frontend (`npm run dev` on `http://localhost:5173`), then run:
```bash
# Backend -> Vite proxy -> SSE RAG integration check
cd backend
python tests/test_e2e_frontend_flow.py
python tests/test_complete_e2e_suite.py

# Production frontend build check
cd ../frontend
npm run build

# Playwright UI layering & PDF reader checks (with Vite running on :5173)
node test_ui_layering_suite.mjs
node test_reader_suite.mjs
```

---

## 15. Deployment Guide

NexusRAG is structured for a decoupled cloud deployment:

1. **Frontend on Vercel:**
   - Root directory: `frontend`, build command: `npm run build`, output directory: `dist`.
   - `frontend/vercel.json` rewrites `/api/:path*` to your Render backend URL and falls back `/(.*)` to `/index.html` for React Router SPA routes.
   - Set `VITE_API_BASE_URL=/api/v1` (or the full Render API base URL).
2. **Backend Container on Render Free Tier:**
   - Build from the root `Dockerfile` (or `backend/Dockerfile`), which installs CPU PyTorch + dependencies from `backend/requirements.txt`, pre-downloads `BAAI/bge-small-en-v1.5` into `/app/.cache/huggingface`, and enables `HF_HUB_OFFLINE=1` / `TRANSFORMERS_OFFLINE=1` so container boots do not fetch weights from HuggingFace.
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1`.
   - Recommended Free-Tier Render env vars: `APP_ENV=production`, `ENABLE_RERANKER=false`, `RAG_SEMAPHORE_MAX=2`, `DB_POOL_SIZE=4`, `DB_MAX_OVERFLOW=4`, plus your Supabase `DATABASE_URL`, Qdrant Cloud (`QDRANT_URL`, `QDRANT_API_KEY`), `GEMINI_API_KEY`, `JWT_SECRET_KEY`, and `CORS_ORIGIN`.
3. **Database & Vector Cluster:**
   - Provision PostgreSQL on Supabase (run `python scripts/apply_supabase_rls_security.py` against Supabase once provisioned) and Qdrant Cloud (`rag_documents`), then run `scripts/run_ingestion.py` per department.

---

## 16. Limitations & Future Improvements

### Current Limitations
- **Render Free Tier Inactivity Sleep & Cold Starts:** Render Free Tier suspends web services after ~15 minutes of inactivity. Waking a suspended instance incurs an unavoidable platform cold-start delay (container boot + ~5.7s Python import locally + DB check + ~17.5s local background BGE-small loading, slower on throttled Free Tier CPU). Keep-alive traffic spoofing is intentionally not used.
- **512 MB RAM Ceiling:** Single Uvicorn worker (`--workers 1`), `RAG_SEMAPHORE_MAX=2`, and `ENABLE_RERANKER=false` by default are required to stay safely under Render's 512 MB limit.
- **Ephemeral Local Files & Process Memory Stores:** Uploaded files written locally and the in-memory JTI blacklist (`_revoked_tokens`), brute-force attempt counters (`_failed_attempts`), and BM25 disk cache live on the container filesystem/process memory; password-change session revocation remains durable across container restarts via persisted PostgreSQL `token_version` and deleted `RefreshToken` rows, whereas uploaded files rely on re-ingestion or external object storage if the container filesystem resets.

### Future Improvements
- Move uploaded binary files to persistent object storage (S3 / Supabase Storage) so original PDFs survive ephemeral container rebuilds without Qdrant text reconstruction.
- Move rate-limiting and token-revocation caches to Redis if scaling horizontally beyond `--workers 1`.
- Add SAML 2.0 / OIDC SSO integration alongside email/password + self-service password rotation.
- Support multi-modal chart and table parsing via vision-capable models during PDF ingestion.

---

## 17. Author & Acknowledgements

**Om Ashok Kulkarni**  
*Full-Stack AI Engineer*  
- **GitHub:** [@46501](https://github.com/46501)
- **Repository:** [NexusRAG — Enterprise AI Knowledge System](https://github.com/46501/NexusRAG-Enterprise-AI-Knowledge-System-)

Built with FastAPI, React, Vite, Tailwind CSS, SQLAlchemy, Qdrant, BAAI BGE embeddings, BM25s, PDF.js, and Google Gemini.
