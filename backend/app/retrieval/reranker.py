import gc
import os
from app.utils.logger import get_logger

logger = get_logger(__name__)

_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
_tokenizer = None
_model = None
_torch = None


def load_reranker() -> None:
    # Deferred / lazy-loaded only if enabled
    pass


def get_reranker():
    global _tokenizer, _model, _torch
    if _torch is None:
        import torch
        torch.set_num_threads(1)
        try:
            torch.set_grad_enabled(False)
        except Exception:
            pass
        _torch = torch
    if _model is None or _tokenizer is None:
        logger.info("Lazy-loading reranker model via Transformers AutoModel...")
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        _tokenizer = AutoTokenizer.from_pretrained(_MODEL_NAME)
        _model = AutoModelForSequenceClassification.from_pretrained(_MODEL_NAME)
        _model.eval()
        gc.collect()
        logger.info("Reranker model loaded successfully")
    return _tokenizer, _model


def rerank(query: str, hits: list[dict], top_k: int = 5) -> list[dict]:
    if not hits:
        return []

    # If reranker is explicitly enabled via ENABLE_RERANKER=true, use CrossEncoder
    if os.getenv("ENABLE_RERANKER", "false").lower() == "true":
        try:
            tokenizer, model = get_reranker()
            pairs_q = [query] * len(hits)
            pairs_d = [hit["text"] for hit in hits]
            inputs = tokenizer(pairs_q, pairs_d, padding=True, truncation=True, max_length=512, return_tensors="pt")
            with _torch.inference_mode():
                scores = model(**inputs).logits.squeeze(-1).numpy().tolist()
                if isinstance(scores, float):
                    scores = [scores]
            ranked = sorted(zip(scores, hits), key=lambda x: x[0], reverse=True)
            results = []
            for score, hit in ranked[:top_k]:
                entry = dict(hit)
                entry["rerank_score"] = float(score)
                results.append(entry)
            logger.info("Reranker selected %d results from %d candidates", len(results), len(hits))
            gc.collect()
            return results
        except Exception as e:
            logger.warning("Reranker failed, falling back to hybrid RRF scores: %s", e)

    # Fast, zero-memory RRF pass-through (ideal for 512MB RAM free-tier instances)
    results = []
    for hit in hits[:top_k]:
        entry = dict(hit)
        entry["rerank_score"] = float(entry.get("rrf_score", 1.0))
        results.append(entry)
    logger.info("RRF ranking selected %d results", len(results))
    return results
