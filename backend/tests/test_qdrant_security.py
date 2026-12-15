import asyncio
import sys
from pathlib import Path

backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app.config import Settings
from scripts.verify_qdrant_integrity import verify_qdrant_integrity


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


def test_live_qdrant_integrity():
    report = asyncio.run(verify_qdrant_integrity())
    assert not report["unexpected_collections"], f"Unexpected collections: {report['unexpected_collections']}"
    assert not report["orphan_doc_ids"], f"Orphan doc IDs: {report['orphan_doc_ids']}"
    assert not report["missing_doc_ids"], f"Missing doc IDs: {report['missing_doc_ids']}"
    assert not report["role_mismatches"], f"Role mismatches: {report['role_mismatches']}"
    assert report["points_count"] > 0
    print(
        f"[PASS] Live Qdrant integrity verified: {report['points_count']} points, "
        f"{report['db_documents']}/{report['qdrant_documents']} docs synced, 0 anomalies"
    )


if __name__ == "__main__":
    test_no_hardcoded_secret_defaults()
    test_qdrant_transport_hardening()
    test_live_qdrant_integrity()
    print("\nALL QDRANT SECURITY & INTEGRITY TESTS PASSED!")
