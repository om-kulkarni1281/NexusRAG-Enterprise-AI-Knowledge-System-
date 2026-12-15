from urllib.parse import urlparse
import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.db.models import Base
from app.utils.logger import get_logger

logger = get_logger(__name__)

_settings = get_settings()

engine = create_async_engine(
    _settings.database_url,
    connect_args={
        "statement_cache_size": 0,
        "prepared_statement_cache_size": 0,
        "timeout": 15,
    },
    # Lean connection pool prevents socket/buffer memory exhaustion on 512MB RAM
    pool_size=int(os.getenv("DB_POOL_SIZE", "4")),
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "4")),
    pool_pre_ping=False,
    pool_recycle=90,
    echo=_settings.app_env == "development",
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db() -> None:
    # Fast-path verification in AUTOCOMMIT mode: 1 network round-trip if schema + RLS already exist
    try:
        async with engine.connect() as conn:
            await conn.execution_options(isolation_level="AUTOCOMMIT")
            check = await conn.execute(text("""
                SELECT
                  (SELECT count(*) FROM pg_class c
                   JOIN pg_namespace n ON n.oid = c.relnamespace
                   WHERE n.nspname = 'public'
                     AND c.relname IN ('users','refresh_tokens','documents','query_logs','feedbacks','security_audit_logs','eval_results')
                     AND c.relrowsecurity = true) AS rls_tables,
                  (SELECT count(*) FROM information_schema.columns
                   WHERE table_schema = 'public'
                     AND table_name = 'users'
                     AND column_name IN ('full_name', 'last_login_at', 'password_changed_at', 'token_version')) AS user_cols
            """))
            row = check.first()
            if row and row.rls_tables == 7 and row.user_cols == 4:
                logger.info("Database schema and RLS verified (fast path)")
                return
    except Exception as e:
        logger.debug("Fast schema verification fallback to full init_db (%s): %s", _settings.masked_database_target, e)

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            try:
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS full_name VARCHAR(255);"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_at TIMESTAMP WITH TIME ZONE;"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_changed_at TIMESTAMP WITH TIME ZONE;"))
                await conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS token_version INTEGER NOT NULL DEFAULT 0;"))
                
                # Ensure Row Level Security (RLS) is strictly enabled across all public tables
                for tbl in ("users", "refresh_tokens", "documents", "query_logs", "feedbacks", "security_audit_logs", "eval_results"):
                    await conn.execute(text(f"ALTER TABLE IF EXISTS public.{tbl} ENABLE ROW LEVEL SECURITY;"))
            except Exception as e:
                logger.warning("Optional users column or RLS migration skipped or already present: %s", e)
        logger.info("Database tables initialised")
    except Exception as exc:
        parsed_db = urlparse(_settings.database_url)
        db_host = (parsed_db.hostname or "").lower()
        if db_host in ("localhost", "127.0.0.1", "::1"):
            logger.error(
                "PostgreSQL connection failed on %s (%s). In cloud deployments (such as Render), configure "
                "DATABASE_URL or POSTGRES_HOST/POSTGRES_USER/POSTGRES_PASSWORD/POSTGRES_DB in environment variables.",
                _settings.masked_database_target,
                type(exc).__name__,
            )
        elif db_host.startswith("db.") and db_host.endswith(".supabase.co"):
            logger.error(
                "PostgreSQL connection failed for direct Supabase host=%s (%s). On Render and IPv4 networks, use "
                "Supabase's IPv4-compatible Session/Transaction Pooler URI (aws-0-<region>.pooler.supabase.com:6543, "
                "username postgres.<project_ref>) in DATABASE_URL instead of db.<project_ref>.supabase.co.",
                _settings.masked_database_target,
                type(exc).__name__,
            )
        else:
            logger.error(
                "PostgreSQL connection failed for target=%s (%s).",
                _settings.masked_database_target,
                type(exc).__name__,
            )
        raise


async def close_db() -> None:
    await engine.dispose()
    logger.info("Database connection pool closed")


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_read_db() -> AsyncSession:
    """Lightweight read-only session in AUTOCOMMIT mode (no BEGIN/COMMIT round-trips)."""
    async with AsyncSessionLocal() as session:
        await session.connection(execution_options={"isolation_level": "AUTOCOMMIT"})
        yield session
