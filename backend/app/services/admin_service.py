"""Admin management, system performance overview, and human review queue logic."""

import logging
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.models.conversation import Conversation, Message, MessageRole
from app.models.document import Document, DocumentStatus
from app.models.quiz import QuizSession
from app.models.review import ReviewDecision, ReviewQueue, ReviewStatus
from app.models.user import User, UserRole
from app.models.workflow import WorkflowCheckpoint
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminUserUpdateRequest,
    ReviewDecisionRequest,
    ReviewDecisionResponse,
    ReviewQueueItemResponse,
)
from app.services.vector_store_service import check_vector_store_health

logger = logging.getLogger(__name__)


def get_admin_overview(db: Session, settings: Settings) -> AdminOverviewResponse:
    """Compute system-wide usage, grounding, and workflow telemetry from MySQL & ChromaDB."""
    total_users = int(db.execute(select(func.count(User.id))).scalar_one() or 0)
    total_students = int(
        db.execute(select(func.count(User.id)).where(User.role == UserRole.STUDENT)).scalar_one()
        or 0
    )
    total_staff = total_users - total_students

    total_docs = int(db.execute(select(func.count(Document.id))).scalar_one() or 0)
    completed_docs = int(
        db.execute(
            select(func.count(Document.id)).where(Document.status == DocumentStatus.COMPLETED)
        ).scalar_one()
        or 0
    )
    failed_docs = int(
        db.execute(
            select(func.count(Document.id)).where(Document.status == DocumentStatus.FAILED)
        ).scalar_one()
        or 0
    )

    try:
        vector_chunks = int(check_vector_store_health(settings).get("total_chunks", 0))
    except Exception as exc:
        logger.warning("Could not query ChromaDB chunk count for overview: %s", exc)
        vector_chunks = 0

    total_conversations = int(
        db.execute(select(func.count(Conversation.id))).scalar_one() or 0
    )
    total_messages = int(db.execute(select(func.count(Message.id))).scalar_one() or 0)
    grounded_answers = int(
        db.execute(
            select(func.count(Message.id)).where(
                Message.role == MessageRole.ASSISTANT,
                Message.is_grounded.is_(True),
            )
        ).scalar_one()
        or 0
    )
    ungrounded_answers = int(
        db.execute(
            select(func.count(Message.id)).where(
                Message.role == MessageRole.ASSISTANT,
                Message.is_grounded.is_(False),
            )
        ).scalar_one()
        or 0
    )
    total_ai = grounded_answers + ungrounded_answers
    grounded_rate = round((grounded_answers / total_ai) * 100.0, 2) if total_ai > 0 else 0.0

    completed_quizzes = int(
        db.execute(
            select(func.count(QuizSession.id)).where(QuizSession.completed_at.is_not(None))
        ).scalar_one()
        or 0
    )
    avg_quiz = float(
        db.execute(
            select(func.avg(QuizSession.score)).where(QuizSession.completed_at.is_not(None))
        ).scalar_one()
        or 0.0
    )

    pending_reviews = int(
        db.execute(
            select(func.count(ReviewQueue.id)).where(
                ReviewQueue.status == ReviewStatus.PENDING
            )
        ).scalar_one()
        or 0
    )
    total_workflows = int(
        db.execute(select(func.count(WorkflowCheckpoint.id))).scalar_one() or 0
    )
    total_retries = int(
        db.execute(select(func.sum(WorkflowCheckpoint.retry_count))).scalar_one() or 0
    )

    return AdminOverviewResponse(
        total_users=total_users,
        total_students=total_students,
        total_staff=total_staff,
        total_documents=total_docs,
        completed_documents=completed_docs,
        failed_documents=failed_docs,
        vector_chunks_indexed=vector_chunks,
        total_conversations=total_conversations,
        total_messages=total_messages,
        grounded_answers=grounded_answers,
        ungrounded_answers=ungrounded_answers,
        grounded_rate_percentage=grounded_rate,
        total_quizzes_completed=completed_quizzes,
        average_quiz_score=round(avg_quiz, 2),
        pending_reviews=pending_reviews,
        total_workflow_runs=total_workflows,
        total_workflow_retries=total_retries,
    )


def list_all_users(db: Session) -> List[User]:
    """List all registered users ordered newest first."""
    stmt = select(User).order_by(User.created_at.desc(), User.id.desc())
    return list(db.execute(stmt).scalars().all())


def update_user_account(
    db: Session,
    target_user_id: int,
    current_staff: User,
    payload: AdminUserUpdateRequest,
) -> User:
    """Update a user's role or active status with self-lockout protection."""
    target = db.execute(select(User).where(User.id == target_user_id)).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if target.id == current_staff.id:
        if payload.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot deactivate your own staff account.",
            )
        if payload.role is not None and payload.role != UserRole.STAFF:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot remove your own staff role.",
            )

    if payload.role is not None:
        target.role = payload.role
    if payload.is_active is not None:
        target.is_active = payload.is_active

    db.commit()
    db.refresh(target)
    return target


def list_all_documents_admin(db: Session) -> List[Document]:
    """Return every uploaded document across the system."""
    stmt = select(Document).order_by(Document.created_at.desc(), Document.id.desc())
    return list(db.execute(stmt).scalars().all())


def update_document_sharing(
    db: Session, document_id: int, is_shared: bool
) -> Document:
    """Toggle whether a document is shared with all students."""
    doc = db.execute(select(Document).where(Document.id == document_id)).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )
    doc.is_shared = is_shared
    db.commit()
    db.refresh(doc)
    return doc


def flag_message_for_review(
    db: Session, current_user: User, message_id: int, reason: str
) -> ReviewQueueItemResponse:
    """Allow a student or staff member to flag an AI response for faculty review."""
    msg = db.execute(
        select(Message)
        .options(selectinload(Message.conversation))
        .where(Message.id == message_id)
    ).scalar_one_or_none()
    if msg is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Message not found.",
        )
    if msg.role != MessageRole.ASSISTANT:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only AI assistant responses can be flagged for review.",
        )
    if (
        current_user.role != UserRole.STAFF
        and msg.conversation.user_id != current_user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only flag responses in your own conversations.",
        )

    # Locate the preceding user question in the same conversation
    prev_user_msg = db.execute(
        select(Message)
        .where(
            Message.conversation_id == msg.conversation_id,
            Message.id < msg.id,
            Message.role == MessageRole.USER,
        )
        .order_by(Message.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    question_text = (
        prev_user_msg.content if prev_user_msg else "(Conversation prompt unavailable)"
    )

    item = ReviewQueue(
        message_id=msg.id,
        user_id=current_user.id,
        question_text=question_text,
        ai_answer=msg.content,
        failure_reason=f"User flagged: {reason.strip()}"[:255],
        status=ReviewStatus.PENDING,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    return ReviewQueueItemResponse(
        id=item.id,
        message_id=item.message_id,
        user_id=item.user_id,
        student_email=current_user.email,
        question_text=item.question_text,
        ai_answer=item.ai_answer,
        failure_reason=item.failure_reason,
        status=item.status,
        created_at=item.created_at,
        updated_at=item.updated_at,
        decisions=[],
    )


def list_review_queue(
    db: Session, status_filter: Optional[ReviewStatus] = None
) -> List[ReviewQueueItemResponse]:
    """Return review queue items with student email and decision audit history."""
    stmt = (
        select(ReviewQueue)
        .options(selectinload(ReviewQueue.user), selectinload(ReviewQueue.decisions))
        .order_by(ReviewQueue.created_at.desc(), ReviewQueue.id.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(ReviewQueue.status == status_filter)

    rows = list(db.execute(stmt).scalars().all())
    return [
        ReviewQueueItemResponse(
            id=item.id,
            message_id=item.message_id,
            user_id=item.user_id,
            student_email=item.user.email if item.user else None,
            question_text=item.question_text,
            ai_answer=item.ai_answer,
            failure_reason=item.failure_reason,
            status=item.status,
            created_at=item.created_at,
            updated_at=item.updated_at,
            decisions=[
                ReviewDecisionResponse.model_validate(d) for d in item.decisions
            ],
        )
        for item in rows
    ]


def submit_review_decision(
    db: Session,
    review_id: int,
    staff_user: User,
    payload: ReviewDecisionRequest,
) -> ReviewQueueItemResponse:
    """Record a faculty decision (approved, corrected, rejected) on a review item."""
    item = db.execute(
        select(ReviewQueue)
        .options(selectinload(ReviewQueue.user), selectinload(ReviewQueue.decisions))
        .where(ReviewQueue.id == review_id)
    ).scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Review queue item not found.",
        )

    target_status = ReviewStatus(payload.decision)
    corrected = (payload.corrected_answer or "").strip() or None
    if target_status == ReviewStatus.CORRECTED and not corrected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a corrected_answer when marking an item as corrected.",
        )

    decision_row = ReviewDecision(
        review_queue_id=item.id,
        reviewer_id=staff_user.id,
        decision=target_status,
        corrected_answer=corrected,
        notes=(payload.notes or "").strip() or None,
    )
    item.status = target_status
    db.add(decision_row)
    db.commit()
    db.refresh(item)
    db.refresh(decision_row)

    return ReviewQueueItemResponse(
        id=item.id,
        message_id=item.message_id,
        user_id=item.user_id,
        student_email=item.user.email if item.user else None,
        question_text=item.question_text,
        ai_answer=item.ai_answer,
        failure_reason=item.failure_reason,
        status=item.status,
        created_at=item.created_at,
        updated_at=item.updated_at,
        decisions=[
            ReviewDecisionResponse.model_validate(d) for d in item.decisions
        ],
    )
