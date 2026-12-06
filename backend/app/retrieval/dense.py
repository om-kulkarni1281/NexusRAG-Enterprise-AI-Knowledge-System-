import asyncio
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchAny, MatchValue, QueryRequest

from app.config import get_settings
from app.retrieval.embedder import embed
from app.utils.logger import get_logger

logger = get_logger(__name__)
_s = get_settings()

_client: AsyncQdrantClient | None = None


def load_dense_client() -> None:
    global _client
    if _s.qdrant_url:
        _client = AsyncQdrantClient(
            url=_s.qdrant_url,
            api_key=_s.qdrant_api_key,
            prefer_grpc=False,
            check_compatibility=False,
            timeout=15.0,
        )
    else:
        _client = AsyncQdrantClient(
            host=_s.qdrant_host,
            port=_s.qdrant_port,
            prefer_grpc=False,
            check_compatibility=False,
            timeout=15.0,
        )
    logger.info("Qdrant async client loaded (prefer_grpc=False, timeout=15.0)")


def get_client() -> AsyncQdrantClient:
    global _client
    if _client is None:
        load_dense_client()
    return _client


def _build_role_filter(allowed_roles: list[str], focus_doc: str | None = None) -> Filter:
    must_conditions = [
        FieldCondition(
            key="role_access",
            match=MatchAny(any=allowed_roles),
        )
    ]
    if focus_doc:
        must_conditions.append(
            FieldCondition(
                key="source",
                match=MatchValue(value=focus_doc),
            )
        )
    return Filter(must=must_conditions)


def _format_points(points) -> list[dict]:
    hits = []
    for r in points:
        payload = r.payload or {}
        hits.append({
            "id": str(r.id),
            "score": r.score,
            "text": payload.get("text", ""),
            "metadata": {k: v for k, v in payload.items() if k != "text"},
        })
    return hits


async def dense_search(
    query: str,
    allowed_roles: list[str],
    top_k: int = 20,
    focus_doc: str | None = None,
) -> list[dict]:
    try:
        loop = asyncio.get_running_loop()
        vectors = await loop.run_in_executor(None, embed, [query])
        if not vectors:
            return []
        vector = vectors[0]

        role_filter = _build_role_filter(allowed_roles, focus_doc)
        response = await get_client().query_points(
            collection_name=_s.qdrant_collection,
            query=vector,
            query_filter=role_filter,
            limit=top_k,
            with_payload=True,
        )

        hits = _format_points(response.points)
        logger.info("Dense search returned %d hits", len(hits))
        return hits
    except Exception as exc:
        logger.warning("Dense search encountered an error (%s); falling back to sparse hits", exc)
        return []


async def dense_search_batch(
    queries: list[str],
    allowed_roles: list[str],
    top_k: int = 20,
    focus_doc: str | None = None,
) -> list[list[dict]]:
    """Embed and search multiple sub-queries in a single batched forward pass and single Qdrant HTTP call."""
    if not queries:
        return []
    if len(queries) == 1:
        return [await dense_search(queries[0], allowed_roles, top_k=top_k, focus_doc=focus_doc)]

    try:
        loop = asyncio.get_running_loop()
        vectors = await loop.run_in_executor(None, embed, queries)
        if not vectors:
            return [[] for _ in queries]

        role_filter = _build_role_filter(allowed_roles, focus_doc)
        requests = [
            QueryRequest(
                query=vec,
                filter=role_filter,
                limit=top_k,
                with_payload=True,
            )
            for vec in vectors
        ]
        responses = await get_client().query_batch_points(
            collection_name=_s.qdrant_collection,
            requests=requests,
        )
        results = [_format_points(resp.points) for resp in responses]
        logger.info("Batch dense search (%d queries) returned %s hits", len(queries), [len(r) for r in results])
        return results
    except Exception as exc:
        logger.warning("Batch dense search failed (%s); falling back to empty dense hits", exc)
        return [[] for _ in queries]
