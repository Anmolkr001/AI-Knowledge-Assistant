"""Quiz generation, listing, and programmatic grading API routes."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.quiz import (
    QuizGenerateRequest,
    QuizResultResponse,
    QuizSessionResponse,
    QuizSessionSummary,
    QuizSubmitRequest,
)
from app.services.quiz_service import (
    generate_quiz_session,
    get_user_quiz_session,
    list_user_quiz_sessions,
    submit_quiz_answers,
)
from app.services.security_service import enforce_ai_rate_limit

router = APIRouter(prefix="/quizzes", tags=["Quizzes"])


@router.post(
    "/generate",
    response_model=QuizSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Generate an interactive quiz from uploaded study documents",
)
def generate_quiz(
    payload: QuizGenerateRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> QuizSessionResponse:
    """Create a quiz session in MySQL and return questions without answer keys."""
    session = generate_quiz_session(
        db=db,
        settings=settings,
        current_user=current_user,
        payload=payload,
    )
    return QuizSessionResponse.model_validate(session)


@router.get(
    "",
    response_model=List[QuizSessionSummary],
    summary="List past and active quiz sessions for the current student",
)
def list_quizzes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[QuizSessionSummary]:
    """Return user's quiz session summaries newest first."""
    sessions = list_user_quiz_sessions(db=db, current_user=current_user)
    return [QuizSessionSummary.model_validate(s) for s in sessions]


@router.get(
    "/{session_id}",
    response_model=QuizSessionResponse,
    summary="Retrieve a quiz session and its questions",
)
def get_quiz_session(
    session_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuizSessionResponse:
    """Return a single owned quiz session."""
    session = get_user_quiz_session(
        db=db, session_id=session_id, current_user=current_user
    )
    return QuizSessionResponse.model_validate(session)


@router.post(
    "/{session_id}/submit",
    response_model=QuizResultResponse,
    summary="Submit quiz answers for deterministic backend grading",
)
def submit_quiz(
    session_id: int,
    payload: QuizSubmitRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuizResultResponse:
    """Grade all submitted answers programmatically and save results in MySQL."""
    return submit_quiz_answers(
        db=db,
        session_id=session_id,
        current_user=current_user,
        answers=payload.answers,
    )
