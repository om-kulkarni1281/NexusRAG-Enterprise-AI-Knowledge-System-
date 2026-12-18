import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.routes import admin, agents, auth, documents, feedback, health, ingest, knowledge_ops, observability, query, security
from app.config import configure_langsmith, get_settings
from app.db.postgres import close_db, init_db
from app.generation.generator import load_generator
from app.retrieval.dense import get_client as get_qdrant_client, load_dense_client
from app.retrieval.embedder import load_embedder
from app.retrieval.reranker import load_reranker
from app.retrieval.sparse import load_sparse_index
from app.security.headers import SecurityHeadersMiddleware
from app.state import init_semaphore, limiter
from app.utils.logger import get_logger

logger = get_logger(__name__)
_s = get_settings()


async def _warmup_qdrant() -> None:
    """Establish Qdrant HTTPS connection pool asynchronously after startup."""
    try:
        await get_qdrant_client().get_collections()
        logger.debug("Qdrant client connection warmed up")
    except Exception as exc:
        logger.debug("Qdrant background warmup skipped: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_langsmith()
    _s.warn_weak_configuration(logger)
    init_semaphore()
    load_dense_client()
    load_sparse_index()
    load_generator()
    load_reranker()
    await init_db()
    # Initialize embedder model and warm up Qdrant HTTP pool asynchronously so port binding & /health are instant
    asyncio.create_task(asyncio.to_thread(load_embedder))
    asyncio.create_task(_warmup_qdrant())
    logger.info("Application startup complete (port ready, embedder loading in background)")
    yield
    await close_db()
    logger.info("Application shutdown complete")


app = FastAPI(
    title="Enterprise RAG",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if _s.app_env == "development" else None,
    redoc_url=None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

_cors_origins = [o.strip() for o in _s.cors_origin.split(",") if o.strip()]
if "https://nexus-rag-enterprise-ai-knowledge-s.vercel.app" not in _cors_origins:
    _cors_origins.append("https://nexus-rag-enterprise-ai-knowledge-s.vercel.app")
if "http://localhost:5173" not in _cors_origins:
    _cors_origins.append("http://localhost:5173")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(auth.router, include_in_schema=False)
app.include_router(admin.router, prefix="/api/v1")
app.include_router(query.router, prefix="/api/v1")
app.include_router(ingest.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(feedback.router, prefix="/api/v1")
app.include_router(agents.router, prefix="/api/v1")
app.include_router(observability.router, prefix="/api/v1")
app.include_router(knowledge_ops.router, prefix="/api/v1")
app.include_router(security.router, prefix="/api/v1")

_STATIC_DIR = Path("/app/frontend/dist")

if _STATIC_DIR.exists():
    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        file_path = _STATIC_DIR / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(_STATIC_DIR / "index.html")

