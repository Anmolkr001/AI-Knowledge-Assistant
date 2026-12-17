"""Pydantic schemas for RAG question answering, citations, and source previews."""

from typing import List, Optional

from pydantic import BaseModel, Field


class AskQuestionRequest(BaseModel):
    """Payload to ask a natural-language question against study documents."""

    question: str = Field(..., min_length=2, max_length=2000)
    conversation_id: Optional[int] = None
    document_ids: Optional[List[int]] = None
    subject: Optional[str] = Field(default=None, max_length=120)
    top_k: Optional[int] = Field(default=None, ge=1, le=20)


class RetrievedSourceSchema(BaseModel):
    """Retrieved document chunk metadata returned alongside an answer."""

    document_id: int
    document_name: str
    page_number: int
    chunk_index: int
    similarity_score: float
    rerank_score: Optional[float] = None
    excerpt: str


class CitationSchema(BaseModel):
    """Verified page-level citation derived strictly from retrieved chunks."""

    citation_id: str
    source_index: int
    document_id: int
    document_name: str
    page_number: int
    citation_label: str
    source_text: str
    similarity_score: float
    rerank_score: Optional[float] = None


class CitationValidationSchema(BaseModel):
    """Validation report confirming citations match retrieved ChromaDB chunks."""

    all_citations_valid: bool
    cited_count: int
    fallback_attached: bool
    invalid_references: List[str] = Field(default_factory=list)


class RetrievalStatsSchema(BaseModel):
    """Diagnostic counts showing vector recall and cross-encoder reranking stats."""

    candidate_count: int
    vector_accepted_count: int = 0
    accepted_count: int
    threshold_used: float
    rerank_threshold_used: float = 0.20
    top_similarity: float
    top_rerank_score: Optional[float] = None
    rerank_applied: bool = False


class AskQuestionResponse(BaseModel):
    """Grounded RAG response with validated citations, workflow trace, and review status."""

    conversation_id: int
    message_id: int
    question: str
    is_follow_up: bool = False
    rewritten_question: Optional[str] = None
    answer: str
    is_grounded: bool
    escalated_to_review: bool = False
    workflow_trace: List[str] = Field(default_factory=list)
    model_used: str
    retrieval_stats: RetrievalStatsSchema
    citations: List[CitationSchema] = Field(default_factory=list)
    citation_validation: Optional[CitationValidationSchema] = None
    sources: List[RetrievedSourceSchema] = Field(default_factory=list)
