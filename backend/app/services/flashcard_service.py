"""Flashcard generation and spaced-recall progress persistence in MySQL."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.progress import Flashcard, FlashcardProgress, FlashcardStatus
from app.models.user import User
from app.schemas.flashcard import (
    FlashcardGenerateRequest,
    FlashcardListResponse,
    FlashcardResponse,
)
from app.services.llm_service import generate_chat_completion
from app.services.progress_service import record_progress_event
from app.services.study_service import (
    _build_context_xml,
    _extract_json_object,
    _gather_study_chunks,
)

FLASHCARD_SYSTEM_PROMPT = """You are creating concise, high-retention study flashcards strictly from uploaded study materials.

Rules:
1. Base every flashcard ONLY on <context>.
2. Make "question" a crisp active-recall prompt and "answer" a clear 1-3 sentence explanation.
3. Include "source_label" citing the document and page number from <context>.
4. Return ONLY valid JSON matching:
{
  "cards": [
    {
      "question": "string",
      "answer": "string",
      "source_label": "string"
    }
  ]
}"""


def _to_flashcard_response(
    card: Flashcard, progress: Optional[FlashcardProgress]
) -> FlashcardResponse:
    return FlashcardResponse(
        id=card.id,
        topic=card.topic,
        question=card.question,
        answer=card.answer,
        source_citation=card.source_citation,
        status=progress.status if progress else FlashcardStatus.NEW,
        review_count=progress.review_count if progress else 0,
        last_reviewed_at=progress.last_reviewed_at if progress else None,
        created_at=card.created_at,
    )


def generate_flashcards_for_user(
    db: Session,
    settings: Settings,
    current_user: User,
    payload: FlashcardGenerateRequest,
) -> List[FlashcardResponse]:
    """Generate flashcards from study documents and persist them with initial progress."""
    chunks, resolved_topic = _gather_study_chunks(
        db=db,
        settings=settings,
        current_user=current_user,
        document_id=payload.document_id,
        topic=payload.topic,
        subject=None,
        max_chunks=8,
    )

    context_xml = _build_context_xml(chunks)
    prompt = (
        f"{context_xml}\n\n"
        f"Topic: {resolved_topic}\n"
        f"Number of Flashcards: {payload.num_cards}\n\n"
        f"Generate exactly {payload.num_cards} study flashcards strictly from <context>."
    )
    raw = generate_chat_completion(
        settings=settings,
        system_prompt=FLASHCARD_SYSTEM_PROMPT,
        user_prompt=prompt,
        temperature=0.3,
    )
    data = _extract_json_object(raw)
    items = [
        item for item in (data.get("cards") or [])
        if isinstance(item, dict) and item.get("question") and item.get("answer")
    ]
    if not items:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to generate valid flashcards from the retrieved content.",
        )

    created: List[tuple[Flashcard, FlashcardProgress]] = []
    for item in items:
        card = Flashcard(
            user_id=current_user.id,
            document_id=payload.document_id,
            topic=resolved_topic[:200],
            question=str(item["question"]).strip(),
            answer=str(item["answer"]).strip(),
            source_citation={"label": str(item.get("source_label") or resolved_topic).strip()},
        )
        db.add(card)
        db.flush()

        progress = FlashcardProgress(
            flashcard_id=card.id,
            user_id=current_user.id,
            status=FlashcardStatus.NEW,
            review_count=0,
        )
        db.add(progress)
        created.append((card, progress))

    db.commit()
    for card, progress in created:
        db.refresh(card)
        db.refresh(progress)

    record_progress_event(
        db=db,
        user_id=current_user.id,
        topic=resolved_topic,
        document_id=payload.document_id,
        increment_sessions=1,
    )

    return [_to_flashcard_response(card, progress) for card, progress in created]


def list_user_flashcards(
    db: Session,
    current_user: User,
    topic: Optional[str] = None,
    status_filter: Optional[FlashcardStatus] = None,
) -> FlashcardListResponse:
    """List flashcards and mastery counts for the authenticated user."""
    stmt = (
        select(Flashcard, FlashcardProgress)
        .outerjoin(
            FlashcardProgress,
            (FlashcardProgress.flashcard_id == Flashcard.id)
            & (FlashcardProgress.user_id == current_user.id),
        )
        .where(Flashcard.user_id == current_user.id)
        .order_by(Flashcard.created_at.desc(), Flashcard.id.desc())
    )
    if topic and topic.strip():
        stmt = stmt.where(Flashcard.topic.ilike(f"%{topic.strip()}%"))

    rows = db.execute(stmt).all()
    all_cards = [_to_flashcard_response(card, progress) for card, progress in rows]

    know_count = sum(1 for c in all_cards if c.status == FlashcardStatus.KNOW)
    review_again_count = sum(
        1 for c in all_cards if c.status == FlashcardStatus.REVIEW_AGAIN
    )
    new_count = sum(1 for c in all_cards if c.status == FlashcardStatus.NEW)

    filtered = (
        [c for c in all_cards if c.status == status_filter]
        if status_filter is not None
        else all_cards
    )

    return FlashcardListResponse(
        total=len(all_cards),
        know_count=know_count,
        review_again_count=review_again_count,
        new_count=new_count,
        cards=filtered,
    )


def update_flashcard_progress(
    db: Session,
    flashcard_id: int,
    current_user: User,
    new_status: str,
) -> FlashcardResponse:
    """Mark a flashcard as 'know' or 'review_again' and increment review count."""
    card = db.execute(
        select(Flashcard).where(Flashcard.id == flashcard_id)
    ).scalar_one_or_none()
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Flashcard not found.",
        )
    if card.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this flashcard.",
        )

    progress = db.execute(
        select(FlashcardProgress).where(
            FlashcardProgress.flashcard_id == card.id,
            FlashcardProgress.user_id == current_user.id,
        )
    ).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    target_status = FlashcardStatus(new_status)

    if progress is None:
        progress = FlashcardProgress(
            flashcard_id=card.id,
            user_id=current_user.id,
            status=target_status,
            review_count=1,
            last_reviewed_at=now,
        )
        db.add(progress)
    else:
        progress.status = target_status
        progress.review_count += 1
        progress.last_reviewed_at = now

    db.commit()
    db.refresh(progress)
    return _to_flashcard_response(card, progress)


def delete_flashcard(db: Session, flashcard_id: int, current_user: User) -> None:
    """Delete an owned flashcard and cascade its progress rows."""
    card = db.execute(
        select(Flashcard).where(Flashcard.id == flashcard_id)
    ).scalar_one_or_none()
    if card is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Flashcard not found.",
        )
    if card.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this flashcard.",
        )
    db.delete(card)
    db.commit()
