"""Cross-encoder reranking service using Sentence Transformers."""

import logging
import math
from functools import lru_cache
from typing import Any, List, Tuple

from sentence_transformers import CrossEncoder

logger = logging.getLogger(__name__)


@lru_cache(maxsize=2)
def get_reranker_model(model_name: str) -> CrossEncoder:
    """Load and cache the configured Sentence Transformers CrossEncoder model."""
    logger.info("Loading CrossEncoder reranker model: %s", model_name)
    return CrossEncoder(model_name)


def sigmoid_score(raw_logit: float) -> float:
    """Map an unbounded cross-encoder logit cleanly into [0.0, 1.0]."""
    clamped = max(-30.0, min(30.0, float(raw_logit)))
    return 1.0 / (1.0 + math.exp(-clamped))


def score_query_passage_pairs(
    query: str, passages: List[str], model_name: str
) -> List[float]:
    """Compute raw cross-encoder relevance logits for (query, passage) pairs."""
    if not passages:
        return []
    model = get_reranker_model(model_name)
    pairs = [(query, passage) for passage in passages]
    raw_scores = model.predict(pairs, show_progress_bar=False)
    return [float(score) for score in raw_scores]


def rerank_chunks(
    query: str,
    chunks: List[dict[str, Any]],
    model_name: str,
    top_k: int = 4,
    min_rerank_score: float = 0.20,
) -> Tuple[List[dict[str, Any]], bool]:
    """Rerank candidate chunks using a cross-encoder and apply relevance threshold."""
    if not chunks:
        return [], True

    passages = [str(chunk.get("text", "")) for chunk in chunks]
    try:
        raw_logits = score_query_passage_pairs(query, passages, model_name=model_name)
    except Exception as exc:
        logger.warning(
            "Cross-encoder reranking failed (%s); falling back to vector ranking.",
            exc,
        )
        return chunks[:top_k], False

    scored_chunks: List[dict[str, Any]] = []
    for chunk, logit in zip(chunks, raw_logits):
        normalized = round(sigmoid_score(logit), 4)
        enriched = {
            **chunk,
            "rerank_logit": round(float(logit), 4),
            "rerank_score": normalized,
        }
        if normalized >= min_rerank_score:
            scored_chunks.append(enriched)

    scored_chunks.sort(
        key=lambda item: (
            item.get("rerank_score", 0.0),
            item.get("similarity_score", 0.0),
        ),
        reverse=True,
    )
    return scored_chunks[:top_k], True
