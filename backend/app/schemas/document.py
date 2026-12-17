"""Pydantic schemas for document upload, listing, and extracted content preview."""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.document import DocumentStatus


class ExtractedSegmentSchema(BaseModel):
    """Represents one extracted page or logical section from a study document."""

    page_number: int = Field(..., ge=1)
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentResponse(BaseModel):
    """Public metadata returned for an uploaded document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_uid: str
    title: str
    original_filename: str
    file_type: str
    mime_type: str
    file_size_bytes: int
    subject: Optional[str] = None
    page_count: int
    chunk_count: int
    status: DocumentStatus
    error_message: Optional[str] = None
    is_shared: bool
    uploaded_by: int
    created_at: datetime
    updated_at: datetime


class DocumentExtractedResponse(BaseModel):
    """Extracted text segments and structural metadata for a document."""

    document_uid: str
    title: str
    file_type: str
    page_count: int
    segments: List[ExtractedSegmentSchema]


class DocumentDeleteResponse(BaseModel):
    """Confirmation payload after deleting a document."""

    message: str
    document_id: int
    document_uid: str


class DocumentChunkSchema(BaseModel):
    """Stored chunk text and metadata retrieved from ChromaDB."""

    chunk_id: str
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class DocumentChunksResponse(BaseModel):
    """List of indexed chunks belonging to a single document."""

    document_id: int
    document_uid: str
    title: str
    chunk_count: int
    chunks: List[DocumentChunkSchema]


class VectorSearchRequest(BaseModel):
    """Semantic search query against accessible document chunks."""

    query: str = Field(..., min_length=2, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=20)
    document_ids: Optional[List[int]] = None
    subject: Optional[str] = Field(default=None, max_length=120)


class VectorSearchMatch(BaseModel):
    """Single vector search result with cosine similarity score."""

    chunk_id: str
    text: str
    similarity_score: float
    distance: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class VectorSearchResponse(BaseModel):
    """Response payload for semantic vector search."""

    query: str
    total_matches: int
    matches: List[VectorSearchMatch]
