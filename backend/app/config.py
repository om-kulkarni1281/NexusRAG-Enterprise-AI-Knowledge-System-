from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
_LOCAL_QDRANT_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "qdrant", "host.docker.internal"})


class Settings(BaseSettings):
    postgres_user: str = "rag_user"
    postgres_password: str = ""
    postgres_db: str = "rag_db"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    database_url_env: str | None = Field(default=None, validation_alias="DATABASE_URL")

    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_url: str | None = None
    qdrant_api_key: str | None = None
    qdrant_collection: str = "rag_documents"

    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7

    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = 30

    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"
    openai_timeout_seconds: int = 30

    app_env: str = "production"
    cors_origin: str = "https://nexus-rag-enterprise-ai-knowledge-s.vercel.app,http://localhost:5173"

    langchain_tracing_v2: bool = False
    langchain_api_key: str = ""
    langchain_project: str = "rag-enterprise"
    langchain_endpoint: str = "https://api.smith.langchain.com"

    model_config = SettingsConfigDict(
        env_file=(str(_ENV_PATH), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    def qdrant_client_kwargs(
        self,
        *,
        timeout: float = 15.0,
        check_compatibility: bool = False,
        prefer_grpc: bool | None = None,
    ) -> dict:
        """Build validated Qdrant client kwargs, enforcing HTTPS and API keys for remote clusters."""
        kwargs: dict = {
            "check_compatibility": check_compatibility,
            "timeout": timeout,
        }
        if prefer_grpc is not None:
            kwargs["prefer_grpc"] = prefer_grpc

        raw_url = (self.qdrant_url or "").strip().rstrip("/")
        raw_key = (self.qdrant_api_key or "").strip() or None

        if raw_url:
            parsed = urlparse(raw_url)
            scheme = (parsed.scheme or "").lower()
            hostname = (parsed.hostname or "").lower()
            is_local = hostname in _LOCAL_QDRANT_HOSTS
            if not is_local:
                if scheme != "https":
                    raise ValueError(
                        "QDRANT_URL must use https:// for remote Qdrant clusters to protect API keys in transit."
                    )
                if not raw_key:
                    raise ValueError(
                        "QDRANT_API_KEY is required when connecting to a remote Qdrant cluster via QDRANT_URL."
                    )
            kwargs["url"] = raw_url
            if raw_key:
                kwargs["api_key"] = raw_key
        else:
            kwargs["host"] = self.qdrant_host
            kwargs["port"] = self.qdrant_port
            if raw_key:
                kwargs["api_key"] = raw_key

        return kwargs

    @property
    def database_url(self) -> str:
        import os

        raw = (self.database_url_env or os.getenv("DATABASE_URL") or "").strip().strip("'\"")
        if raw:
            if raw.startswith("postgres://"):
                raw = raw.replace("postgres://", "postgresql+asyncpg://", 1)
            elif raw.startswith("postgresql://") and not raw.startswith("postgresql+asyncpg://"):
                raw = raw.replace("postgresql://", "postgresql+asyncpg://", 1)

            parsed = urlparse(raw)
            if parsed.query:
                params = []
                for k, v in parse_qsl(parsed.query, keep_blank_values=True):
                    kl = k.lower()
                    if kl in ("pgbouncer", "connection_limit", "supa"):
                        continue
                    if kl == "sslmode":
                        params.append(("ssl", v))
                    else:
                        params.append((k, v))
                raw = urlunparse(parsed._replace(query=urlencode(params)))
            return raw

        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def sync_database_url(self) -> str:
        url = self.database_url.replace("+asyncpg", "+psycopg2", 1)
        parsed = urlparse(url)
        if parsed.query:
            params = [("sslmode" if k.lower() == "ssl" else k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)]
            url = urlunparse(parsed._replace(query=urlencode(params)))
        return url

    @property
    def masked_database_target(self) -> str:
        parsed = urlparse(self.database_url)
        return f"{parsed.scheme}://{parsed.hostname or 'unknown'}:{parsed.port or 5432}{parsed.path}"

    def warn_weak_configuration(self, log) -> None:
        """Emit non-sensitive warnings for insecure placeholder or weak secrets."""
        jwt_key = (self.jwt_secret_key or "").strip()
        if jwt_key.lower() in {"changeme", "secret", "dev-secret", "<generate-via-openssl-rand-hex-32>"} or len(jwt_key) < 32:
            log.warning(
                "SECURITY WARNING: JWT_SECRET_KEY is weak or uses a placeholder value (length=%d). "
                "Generate a 32+ byte random secret (e.g. openssl rand -hex 32) in .env / deployment settings.",
                len(jwt_key),
            )
        if self.qdrant_url and not (self.qdrant_api_key or "").strip():
            log.warning("SECURITY WARNING: QDRANT_URL is configured without QDRANT_API_KEY.")

    @property
    def langsmith_enabled(self) -> bool:
        return (
            self.app_env == "production"
            and self.langchain_tracing_v2
            and bool(self.langchain_api_key)
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


def configure_langsmith() -> None:
    import os

    s = get_settings()
    if s.langsmith_enabled:
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_API_KEY"] = s.langchain_api_key
        os.environ["LANGCHAIN_PROJECT"] = s.langchain_project
        os.environ["LANGCHAIN_ENDPOINT"] = s.langchain_endpoint
    else:
        os.environ["LANGCHAIN_TRACING_V2"] = "false"
        os.environ.pop("LANGCHAIN_API_KEY", None)
