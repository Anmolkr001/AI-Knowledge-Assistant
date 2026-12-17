"""Human review queue and AI response feedback API routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_staff
from app.database import get_db
from app.models.review import ReviewStatus
from app.models.user import User
from app.schemas.admin import (
    FlagMessageRequest,
    ReviewDecisionRequest,
    ReviewQueueItemResponse,
)
from app.services.admin_service import (
    flag_message_for_review,
    list_review_queue,
    submit_review_decision,
)

router = APIRouter(prefix="/reviews", tags=["Reviews"])


@router.post(
    "/flag",
    response_model=ReviewQueueItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Flag an AI response for faculty review",
)
def flag_ai_response(
    payload: FlagMessageRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReviewQueueItemResponse:
    """Allow students or staff to report questionable AI answers."""
    return flag_message_for_review(
        db=db,
        current_user=current_user,
        message_id=payload.message_id,
        reason=payload.reason,
    )


@router.get(
    "/queue",
    response_model=List[ReviewQueueItemResponse],
    summary="List queued AI responses awaiting or completed in faculty review",
)
def read_review_queue(
    status_filter: Optional[ReviewStatus] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> List[ReviewQueueItemResponse]:
    """Return review queue items and decision audit history (staff only)."""
    return list_review_queue(db=db, status_filter=status_filter)


@router.post(
    "/{review_id}/decision",
    response_model=ReviewQueueItemResponse,
    summary="Submit a faculty decision (approved, corrected, rejected)",
)
def create_review_decision(
    review_id: int,
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
    staff_user: User = Depends(require_staff),
) -> ReviewQueueItemResponse:
    """Record a staff review decision on a queued AI answer."""
    return submit_review_decision(
        db=db,
        review_id=review_id,
        staff_user=staff_user,
        payload=payload,
    )
