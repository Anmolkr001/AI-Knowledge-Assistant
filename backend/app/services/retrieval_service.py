"""Two-stage document retrieval: bi-encoder vector recall + cross-encoder reranking."""

from typing import Any, List, Optional

from app.config import Settings
from app.models.user import User, UserRole
from app.services.embedding_service import embed_query
from app.services.reranker_service import rerank_chunks
from app.services.vector_store_service import search_with_filters


def retrieve_relevant_chunks(
    settings: Settings,
    current_user: User,
    query: str,
    top_k: Optional[int] = None,
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
    min_similarity: Optional[float] = None,
    deeper_search: bool = False,
) -> tuple[List[dict[str, Any]], dict[str, Any]]:
    """Retrieve candidate chunks from ChromaDB and rerank top results."""
    final_k = top_k or settings.rag_top_k
    candidate_k = max(settings.rag_candidate_k, final_k * 2)
    sim_threshold = (
        settings.rag_min_similarity_threshold
        if min_similarity is None
        else min_similarity
    )
    rerank_threshold = settings.rag_min_rerank_score

    if deeper_search:
        candidate_k = min(50, candidate_k * 2)
        sim_threshold = max(0.10, sim_threshold - 0.08)
        rerank_threshold = max(0.10, rerank_threshold - 0.08)

    query_vector = embed_query(query, model_name=settings.embedding_model)
    candidates = search_with_filters(
        settings=settings,
        query_embedding=query_vector,
        user_id=current_user.id,
        is_staff=(current_user.role == UserRole.STAFF),
        top_k=candidate_k,
        document_ids=document_ids,
        subject=subject,
    )

    vector_accepted = [
        item for item in candidates if item.get("similarity_score", 0.0) >= sim_threshold
    ]
    top_sim = (
        max(item.get("similarity_score", 0.0) for item in candidates)
        if candidates
        else 0.0
    )

    rerank_applied = False
    if vector_accepted and settings.rag_enable_reranking:
        selected, rerank_applied = rerank_chunks(
            query=query,
            chunks=vector_accepted,
            model_name=settings.reranker_model,
            top_k=final_k,
            min_rerank_score=rerank_threshold,
        )
    else:
        selected = vector_accepted[:final_k]

    top_rerank = (
        max((item.get("rerank_score") or 0.0) for item in selected)
        if selected and rerank_applied
        else None
    )

    stats = {
        "candidate_count": len(candidates),
        "vector_accepted_count": len(vector_accepted),
        "accepted_count": len(selected),
        "threshold_used": round(float(sim_threshold), 4),
        "rerank_threshold_used": round(float(rerank_threshold), 4),
        "top_similarity": round(float(top_sim), 4),
        "top_rerank_score": round(float(top_rerank), 4) if top_rerank is not None else None,
        "rerank_applied": rerank_applied,
    }
    return selected, stats
