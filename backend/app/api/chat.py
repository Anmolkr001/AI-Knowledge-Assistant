"""RAG question answering API routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.chat import AskQuestionRequest, AskQuestionResponse
from app.services.rag_service import answer_question_with_rag
from app.services.security_service import enforce_ai_rate_limit

router = APIRouter(prefix="/chat", tags=["Chat & RAG"])


@router.post(
    "/ask",
    response_model=AskQuestionResponse,
    dependencies=[Depends(enforce_ai_rate_limit)],
    summary="Ask a natural-language or follow-up question grounded in study documents",
)
def ask_question(
    payload: AskQuestionRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> AskQuestionResponse:
    """Persist chat turns, rewrite follow-ups, retrieve context, and cite sources."""
    return answer_question_with_rag(
        db=db,
        settings=settings,
        current_user=current_user,
        question=payload.question,
        conversation_id=payload.conversation_id,
        document_ids=payload.document_ids,
        subject=payload.subject,
        top_k=payload.top_k,
    )
