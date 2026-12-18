import subprocess
import sys
from pathlib import Path

backend_dir = str(Path(__file__).resolve().parent.parent)
repo_root = Path(__file__).resolve().parents[2]
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.config import Settings


def test_no_hardcoded_secret_defaults():
    fields = Settings.model_fields
    assert fields["postgres_password"].default == "", "postgres_password must default empty"
    assert fields["postgres_host"].default == "localhost", "postgres_host must default localhost"
    assert fields["postgres_user"].default == "rag_user", "postgres_user must not hardcode prod user"
    assert fields["qdrant_url"].default is None, "qdrant_url must default None"
    assert fields["qdrant_api_key"].default is None, "qdrant_api_key must default None"
    print("[PASS] Settings class defaults contain zero hardcoded cloud URLs or credentials")


def test_qdrant_transport_hardening():
    # Reject cleartext http:// for remote Qdrant Cloud URL
    try:
        s_http = Settings(
            _env_file=None,
            jwt_secret_key="test-secret-only-not-prod",
            gemini_api_key="test-gemini-placeholder",
            qdrant_url="http://example-cluster.us-west-2-0.aws.cloud.qdrant.io",
            qdrant_api_key="test-key",
        )
        s_http.qdrant_client_kwargs()
        raise AssertionError("Cleartext HTTP remote Qdrant URL should have been rejected")
    except ValueError as exc:
        assert "https://" in str(exc)

    # Reject missing API key for remote Qdrant Cloud URL
    try:
        s_nokey = Settings(
            _env_file=None,
            jwt_secret_key="test-secret-only-not-prod",
            gemini_api_key="test-gemini-placeholder",
            qdrant_url="https://example-cluster.us-west-2-0.aws.cloud.qdrant.io",
            qdrant_api_key=None,
        )
        s_nokey.qdrant_client_kwargs()
        raise AssertionError("Remote Qdrant URL without API key should have been rejected")
    except ValueError as exc:
        assert "QDRANT_API_KEY" in str(exc)

    # Accept valid HTTPS remote cluster + key (stripping trailing slash & whitespace)
    s_https = Settings(
        _env_file=None,
        jwt_secret_key="test-secret-only-not-prod",
        gemini_api_key="test-gemini-placeholder",
        qdrant_url="https://example-cluster.us-west-2-0.aws.cloud.qdrant.io/ ",
        qdrant_api_key=" rotated-key ",
    )
    kw = s_https.qdrant_client_kwargs(prefer_grpc=False, timeout=15.0)
    assert kw["url"] == "https://example-cluster.us-west-2-0.aws.cloud.qdrant.io"
    assert kw["api_key"] == "rotated-key"
    assert kw["prefer_grpc"] is False

    # Allow local Docker/dev Qdrant without forcing TLS
    s_local = Settings(
        _env_file=None,
        jwt_secret_key="test-secret-only-not-prod",
        gemini_api_key="test-gemini-placeholder",
        qdrant_url="http://localhost:6333",
        qdrant_api_key=None,
    )
    kw_local = s_local.qdrant_client_kwargs()
    assert kw_local["url"] == "http://localhost:6333"
    print("[PASS] Remote Qdrant TLS (https://) and API-key enforcement verified")


def test_database_url_normalization():
    s = Settings(
        _env_file=None,
        jwt_secret_key="test-secret-only-not-prod",
        gemini_api_key="test-gemini-placeholder",
        DATABASE_URL='"postgresql://u:secretpass@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?sslmode=require&pgbouncer=true"',
    )
    async_url = s.database_url
    sync_url = s.sync_database_url
    masked = s.masked_database_target

    assert async_url.startswith("postgresql+asyncpg://"), async_url
    assert "pgbouncer" not in async_url
    assert "ssl=require" in async_url
    assert "sslmode" not in async_url
    assert sync_url.startswith("postgresql+psycopg2://")
    assert "sslmode=require" in sync_url
    assert "secretpass" not in masked and "u@" not in masked
    assert masked == "postgresql+asyncpg://aws-0-eu-west-1.pooler.supabase.com:6543/postgres"
    print("[PASS] DATABASE_URL asyncpg/psycopg2 normalization and credential redaction verified")


def test_env_and_gitignore_hygiene():
    root_gitignore = (repo_root / ".gitignore").read_text(encoding="utf-8")
    backend_gitignore = (repo_root / "backend" / ".gitignore").read_text(encoding="utf-8")
    for text in (root_gitignore, backend_gitignore):
        assert ".env" in text
        assert ".env.*" in text

    tracked_env = subprocess.check_output(
        ["git", "ls-files", "*env*"],
        cwd=repo_root,
        text=True,
    ).splitlines()
    for path in tracked_env:
        assert path.endswith(".env.example") or "audit_phase1_env" in path, f"Sensitive env file tracked: {path}"

    env_example = (repo_root / "backend" / ".env.example").read_text(encoding="utf-8")
    assert "JWT_SECRET_KEY=changeme" not in env_example
    assert "POSTGRES_PASSWORD=changeme" not in env_example
    print("[PASS] .gitignore coverage and untracked .env hygiene verified")


if __name__ == "__main__":
    test_no_hardcoded_secret_defaults()
    test_qdrant_transport_hardening()
    test_database_url_normalization()
    test_env_and_gitignore_hygiene()
    print("\nALL CONFIG & QDRANT SECURITY UNIT TESTS PASSED!")
