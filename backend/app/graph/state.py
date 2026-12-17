"""Typed state definition for the controlled LangGraph RAG workflow."""

from typing import Any, List, Optional, TypedDict


class RAGWorkflowState(TypedDict, total=False):
    """State passed and updated across LangGraph workflow nodes."""

    # Inputs
    question: str
    conversation_id: int
    document_ids: Optional[List[int]]
    subject: Optional[str]
    top_k: Optional[int]

    # Node 1 & 2: Classification & Rewriting
    classification: str  # "prompt_injection" | "greeting" | "follow_up" | "standalone"
    is_follow_up: bool
    rewritten_question: Optional[str]
    effective_query: str

    # Node 3: Retrieval
    chunks: List[dict[str, Any]]
    retrieval_stats: dict[str, Any]
    retrieval_attempts: int
    deeper_search: bool

    # Node 4 & 5: Generation & Validation
    raw_answer: str
    final_answer: str
    citations: List[dict[str, Any]]
    citation_validation: dict[str, Any]
    is_grounded: bool
    generation_attempts: int
    validation_passed: bool
    validation_reason: str

    # Node 6 & 7: Retry & Human Review
    retry_target: Optional[str]  # "retrieval" | "generation" | None
    escalated_to_review: bool
    review_reason: Optional[str]

    # Traceability
    nodes_executed: List[str]
