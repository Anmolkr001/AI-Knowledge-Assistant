"""Study Guide and Placement Interview Practice API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.study import (
    InterviewPracticeRequest,
    InterviewPracticeResponse,
    StudyGuideRequest,
    StudyGuideResponse,
)
from app.services.study_service import (
    generate_interview_practice,
    generate_study_guide,
)
from app.services.security_service import enforce_ai_rate_limit

router = APIRouter(prefix="/study", tags=["Study Tools"])


@router.post(
    "/guide",
    response_model=StudyGuideResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Generate an exam-ready study guide from uploaded documents",
)
def create_study_guide(
    payload: StudyGuideRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> StudyGuideResponse:
    """Generate summaries, concepts, definitions, formulas, and exam prep points."""
    return generate_study_guide(
        db=db,
        settings=settings,
        current_user=current_user,
        document_id=payload.document_id,
        topic=payload.topic,
        subject=payload.subject,
        max_chunks=payload.max_chunks,
    )


@router.post(
    "/interview",
    response_model=InterviewPracticeResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Generate placement interview practice questions from study documents",
)
def create_interview_practice(
    payload: InterviewPracticeRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> InterviewPracticeResponse:
    """Generate technical & conceptual interview questions, follow-ups, and model answers."""
    return generate_interview_practice(
        db=db,
        settings=settings,
        current_user=current_user,
        document_id=payload.document_id,
        topic=payload.topic,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
    )
