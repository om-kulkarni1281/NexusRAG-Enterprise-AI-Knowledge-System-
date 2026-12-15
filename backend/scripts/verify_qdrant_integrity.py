import asyncio
import sys
from pathlib import Path
from urllib.parse import urlparse

backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from sqlalchemy import select

from app.config import _LOCAL_QDRANT_HOSTS, get_settings
from app.db.models import Document
from app.db.postgres import AsyncSessionLocal, close_db
from app.retrieval.dense import get_client as get_qdrant_client


async def verify_qdrant_integrity() -> dict:
    """Verify Qdrant Cloud transport security, key authentication, collections, and DB RBAC parity."""
    settings = get_settings()
    kwargs = settings.qdrant_client_kwargs(prefer_grpc=False, timeout=15.0)
    target_desc = "local_host"
    if "url" in kwargs:
        parsed = urlparse(kwargs["url"])
        host_lower = (parsed.hostname or "").lower()
        target_desc = (
            f"{parsed.scheme}://{host_lower}"
            if host_lower in _LOCAL_QDRANT_HOSTS
            else f"{parsed.scheme}://<redacted-qdrant-host>"
        )
        if host_lower not in _LOCAL_QDRANT_HOSTS:
            assert parsed.scheme == "https", "Remote Qdrant URL must use HTTPS"
            assert bool(kwargs.get("api_key")), "Remote Qdrant cluster requires QDRANT_API_KEY"

    client = get_qdrant_client()
    collections = [c.name for c in (await client.get_collections()).collections]
    expected_col = settings.qdrant_collection
    unexpected_cols = [c for c in collections if c != expected_col]

    if expected_col not in collections:
        raise RuntimeError(f"Expected Qdrant collection '{expected_col}' not found in {collections}")

    col_info = await client.get_collection(expected_col)

    qdrant_docs: dict[str, dict] = {}
    offset = None
    while True:
        points, offset = await client.scroll(
            expected_col,
            offset=offset,
            limit=500,
            with_payload=True,
            with_vectors=False,
        )
        for p in points:
            payload = p.payload or {}
            doc_id = str(payload.get("doc_id", ""))
            entry = qdrant_docs.setdefault(doc_id, {"roles": set(), "chunks": 0})
            entry["roles"].add(payload.get("role_access"))
            entry["chunks"] += 1
        if offset is None:
            break

    async with AsyncSessionLocal() as db:
        rows = (await db.execute(select(Document))).scalars().all()
        db_docs = {str(d.id): d.department.value for d in rows}
    await close_db()

    orphan_doc_ids = sorted(set(qdrant_docs.keys()) - set(db_docs.keys()))
    missing_doc_ids = sorted(set(db_docs.keys()) - set(qdrant_docs.keys()))
    role_mismatches = sorted(
        did
        for did, meta in qdrant_docs.items()
        if did in db_docs and (len(meta["roles"]) != 1 or db_docs[did] not in meta["roles"])
    )

    return {
        "target": target_desc,
        "collections": collections,
        "unexpected_collections": unexpected_cols,
        "collection_status": str(col_info.status),
        "points_count": int(col_info.points_count or 0),
        "db_documents": len(db_docs),
        "qdrant_documents": len(qdrant_docs),
        "orphan_doc_ids": orphan_doc_ids,
        "missing_doc_ids": missing_doc_ids,
        "role_mismatches": role_mismatches,
    }


def main() -> None:
    report = asyncio.run(verify_qdrant_integrity())
    print("=" * 68)
    print("NEXUSRAG QDRANT SECURITY & INTEGRITY VERIFICATION")
    print("=" * 68)
    print(f"Endpoint:               {report['target']}")
    print(f"Collections:            {report['collections']}")
    print(f"Collection status:      {report['collection_status']}")
    print(f"Points indexed:         {report['points_count']}")
    print(f"DB / Qdrant docs:       {report['db_documents']} / {report['qdrant_documents']}")
    print(f"Unexpected collections: {len(report['unexpected_collections'])}")
    print(f"Orphan doc_ids:         {len(report['orphan_doc_ids'])}")
    print(f"Missing doc_ids:        {len(report['missing_doc_ids'])}")
    print(f"Role-access mismatches: {len(report['role_mismatches'])}")

    if (
        report["unexpected_collections"]
        or report["orphan_doc_ids"]
        or report["missing_doc_ids"]
        or report["role_mismatches"]
    ):
        print("[FAIL] Qdrant cluster integrity anomaly detected!")
        sys.exit(1)

    print("[PASS] Qdrant cluster transport, collection, and RBAC parity verified clean.")


if __name__ == "__main__":
    main()
