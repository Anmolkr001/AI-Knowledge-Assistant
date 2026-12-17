"""Unit tests for Sentence Transformers cross-encoder reranking and two-stage retrieval."""

from app.config import Settings
from app.models.user import User, UserRole
from app.services import reranker_service, retrieval_service


def make_student() -> User:
    return User(
        id=1,
        full_name="Test Student",
        email="student@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )


def test_sigmoid_score_normalization_bounds() -> None:
    """Sigmoid must map raw cross-encoder logits monotonically into [0, 1]."""
    low = reranker_service.sigmoid_score(-8.0)
    mid = reranker_service.sigmoid_score(0.0)
    high = reranker_service.sigmoid_score(8.0)
    assert 0.0 < low < 0.01
    assert abs(mid - 0.5) < 1e-6
    assert 0.99 < high <= 1.0


def test_reranker_reorders_and_filters_irrelevant_chunks(monkeypatch) -> None:
    """Cross-encoder should promote genuinely relevant chunks and drop weak ones."""
    chunks = [
        {"chunk_id": "c1", "text": "Unrelated topic about compilers", "similarity_score": 0.72},
        {"chunk_id": "c2", "text": "Round Robin scheduling gives each process a time quantum.", "similarity_score": 0.55},
        {"chunk_id": "c3", "text": "Context switching overhead increases if quantum is tiny.", "similarity_score": 0.50},
        {"chunk_id": "c4", "text": "Random noise chunk", "similarity_score": 0.65},
    ]

    # Logits: c1=-4.0 (drop), c2=+4.5 (rank #1), c3=+2.0 (rank #2), c4=-3.0 (drop)
    monkeypatch.setattr(
        reranker_service,
        "score_query_passage_pairs",
        lambda query, passages, model_name: [-4.0, 4.5, 2.0, -3.0],
    )

    reranked, applied = reranker_service.rerank_chunks(
        query="How does Round Robin scheduling work?",
        chunks=chunks,
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
        top_k=3,
        min_rerank_score=0.20,
    )

    assert applied is True
    assert [c["chunk_id"] for c in reranked] == ["c2", "c3"]
    assert reranked[0]["rerank_score"] > reranked[1]["rerank_score"]


def test_two_stage_retrieval_retrieves_candidates_then_reranks(monkeypatch) -> None:
    """Retrieval must fetch candidate_k chunks from ChromaDB and rerank to top_k."""
    recorded = {}

    monkeypatch.setattr(
        retrieval_service,
        "embed_query",
        lambda query, model_name: [1.0, 0.0, 0.0],
    )

    def fake_search_with_filters(**kwargs):
        recorded["candidate_k"] = kwargs["top_k"]
        return [
            {
                "chunk_id": f"c{i}",
                "text": f"Candidate chunk {i}",
                "similarity_score": 0.80 - (i * 0.03),
                "metadata": {"document_id": 1, "document_name": "OS.pdf", "page_number": i + 1},
            }
            for i in range(10)
        ]

    monkeypatch.setattr(
        retrieval_service,
        "search_with_filters",
        fake_search_with_filters,
    )
    monkeypatch.setattr(
        reranker_service,
        "score_query_passage_pairs",
        lambda query, passages, model_name: [
            -2.0 if i < 7 else float(i) for i in range(len(passages))
        ],
    )

    settings = Settings(
        rag_candidate_k=10,
        rag_top_k=4,
        rag_min_similarity_threshold=0.25,
        rag_min_rerank_score=0.20,
        rag_enable_reranking=True,
    )
    selected, stats = retrieval_service.retrieve_relevant_chunks(
        settings=settings,
        current_user=make_student(),
        query="What is deadlock?",
    )

    assert recorded["candidate_k"] == 10
    assert stats["candidate_count"] == 10
    assert stats["rerank_applied"] is True
    assert stats["accepted_count"] == 3
    assert [c["chunk_id"] for c in selected] == ["c9", "c8", "c7"]
