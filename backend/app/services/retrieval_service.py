"""Document retrieval service applying embeddings, metadata filters, and thresholds."""

from typing import Any, List, Optional

from app.config import Settings
from app.models.user import User, UserRole
from app.services.embedding_service import embed_query
from app.services.vector_store_service import search_with_filters


def retrieve_relevant_chunks(
    settings: Settings,
    current_user: User,
    query: str,
    top_k: Optional[int] = None,
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
    min_similarity: Optional[float] = None,
) -> tuple[List[dict[str, Any]], dict[str, Any]]:
    """Retrieve candidate chunks from ChromaDB and filter by similarity threshold."""
    k = top_k or settings.rag_top_k
    threshold = (
        settings.rag_min_similarity_threshold
        if min_similarity is None
        else min_similarity
    )

    query_vector = embed_query(query, model_name=settings.embedding_model)
    candidates = search_with_filters(
        settings=settings,
        query_embedding=query_vector,
        user_id=current_user.id,
        is_staff=(current_user.role == UserRole.STAFF),
        top_k=k,
        document_ids=document_ids,
        subject=subject,
    )

    accepted = [
        item for item in candidates if item.get("similarity_score", 0.0) >= threshold
    ]
    top_sim = (
        max(item.get("similarity_score", 0.0) for item in candidates)
        if candidates
        else 0.0
    )

    stats = {
        "candidate_count": len(candidates),
        "accepted_count": len(accepted),
        "threshold_used": threshold,
        "top_similarity": round(float(top_sim), 4),
    }
    return accepted, stats
