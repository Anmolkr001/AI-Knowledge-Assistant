"""Flashcard generation and spaced-recall progress API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models.progress import FlashcardStatus
from app.models.user import User
from app.schemas.flashcard import (
    FlashcardGenerateRequest,
    FlashcardListResponse,
    FlashcardProgressUpdateRequest,
    FlashcardResponse,
)
from app.services.flashcard_service import (
    delete_flashcard,
    generate_flashcards_for_user,
    list_user_flashcards,
    update_flashcard_progress,
)
from app.services.security_service import enforce_ai_rate_limit

router = APIRouter(prefix="/flashcards", tags=["Flashcards"])


@router.post(
    "/generate",
    response_model=List[FlashcardResponse],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Generate study flashcards from uploaded documents",
)
def generate_flashcards(
    payload: FlashcardGenerateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> List[FlashcardResponse]:
    """Generate flashcards and initialize recall progress in MySQL."""
    return generate_flashcards_for_user(
        db=db,
        settings=settings,
        current_user=current_user,
        payload=payload,
    )


@router.get(
    "",
    response_model=FlashcardListResponse,
    summary="List student's flashcards and mastery summary counts",
)
def list_flashcards(
    topic: Optional[str] = Query(default=None, max_length=200),
    status_filter: Optional[FlashcardStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FlashcardListResponse:
    """Return user's flashcards optionally filtered by topic or recall status."""
    return list_user_flashcards(
        db=db,
        current_user=current_user,
        topic=topic,
        status_filter=status_filter,
    )


@router.patch(
    "/{flashcard_id}/progress",
    response_model=FlashcardResponse,
    summary="Mark a flashcard as 'know' or 'review_again'",
)
def mark_flashcard_progress(
    flashcard_id: int,
    payload: FlashcardProgressUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FlashcardResponse:
    """Update student recall progress for a flashcard in MySQL."""
    return update_flashcard_progress(
        db=db,
        flashcard_id=flashcard_id,
        current_user=current_user,
        new_status=payload.status,
    )


@router.delete(
    "/{flashcard_id}",
    summary="Delete an owned flashcard",
)
def remove_flashcard(
    flashcard_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    """Delete an owned flashcard from MySQL."""
    delete_flashcard(db=db, flashcard_id=flashcard_id, current_user=current_user)
    return {"message": "Flashcard deleted successfully."}
