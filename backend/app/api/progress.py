"""Student learning progress and dashboard analytics routes."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.progress import (
    LogStudySessionRequest,
    StudentDashboardResponse,
    TopicProgressSchema,
)
from app.services.progress_service import (
    get_student_dashboard,
    record_progress_event,
)

router = APIRouter(prefix="/progress", tags=["Progress"])


@router.get(
    "/dashboard",
    response_model=StudentDashboardResponse,
    summary="Get aggregated student learning metrics and recent activity",
)
def read_student_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StudentDashboardResponse:
    """Return document, chat, quiz, flashcard, and topic progress from MySQL."""
    return get_student_dashboard(db=db, current_user=current_user)


@router.post(
    "/study-session",
    response_model=TopicProgressSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Log a study session for a topic",
)
def log_study_session(
    payload: LogStudySessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TopicProgressSchema:
    """Increment study session count for the specified topic in MySQL."""
    record = record_progress_event(
        db=db,
        user_id=current_user.id,
        topic=payload.topic,
        document_id=payload.document_id,
        increment_sessions=1,
    )
    return TopicProgressSchema.model_validate(record)
