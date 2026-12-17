"""Sentence Transformers embedding service with lazy model caching."""

import logging
from functools import lru_cache
from typing import List

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


@lru_cache(maxsize=2)
def get_embedding_model(model_name: str) -> SentenceTransformer:
    """Load and cache the configured SentenceTransformer model."""
    logger.info("Loading SentenceTransformer embedding model: %s", model_name)
    return SentenceTransformer(model_name)


def embed_texts(texts: List[str], model_name: str) -> List[List[float]]:
    """Generate L2-normalized dense vector embeddings for document chunks."""
    if not texts:
        return []
    model = get_embedding_model(model_name)
    vectors = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def embed_query(query: str, model_name: str) -> List[float]:
    """Generate a single L2-normalized embedding vector for a search query."""
    cleaned = query.strip()
    if not cleaned:
        raise ValueError("Query text cannot be empty.")
    model = get_embedding_model(model_name)
    vector = model.encode(
        cleaned,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vector.tolist()


def get_embedding_dimension(model_name: str) -> int:
    """Return output embedding vector dimension for the configured model."""
    model = get_embedding_model(model_name)
    return int(model.get_sentence_embedding_dimension())
