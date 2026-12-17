"""Pydantic schemas for Flashcard generation and mastery progress tracking."""

from datetime import datetime
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field

from app.models.progress import FlashcardStatus


class FlashcardGenerateRequest(BaseModel):
    """Parameters to generate study flashcards from uploaded documents."""

    document_id: Optional[int] = None
    topic: Optional[str] = Field(default=None, max_length=200)
    num_cards: int = Field(default=6, ge=2, le=20)


class FlashcardResponse(BaseModel):
    """Flashcard paired with the student's current recall status."""

    id: int
    topic: str
    question: str
    answer: str
    source_citation: Optional[dict[str, Any]] = None
    status: FlashcardStatus
    review_count: int
    last_reviewed_at: Optional[datetime] = None
    created_at: datetime


class FlashcardProgressUpdateRequest(BaseModel):
    """Student self-assessment mark for a flashcard."""

    status: Literal["know", "review_again"]


class FlashcardListResponse(BaseModel):
    """Student's flashcard deck with mastery summary counts."""

    total: int
    know_count: int
    review_again_count: int
    new_count: int
    cards: List[FlashcardResponse]
