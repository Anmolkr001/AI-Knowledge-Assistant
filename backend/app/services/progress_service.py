"""Learning progress tracking and Student Dashboard aggregation service."""

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message, MessageRole
from app.models.document import Document
from app.models.progress import (
    Flashcard,
    FlashcardProgress,
    FlashcardStatus,
    StudyProgress,
)
from app.models.quiz import QuizSession
from app.models.user import User, UserRole
from app.schemas.progress import (
    FlashcardMasterySchema,
    RecentConversationSchema,
    RecentQuizSchema,
    StudentDashboardResponse,
    TopicProgressSchema,
)

logger = logging.getLogger(__name__)


def update_rolling_average(
    previous_avg: float, previous_count: int, new_score: float
) -> float:
    """Compute exact updated rolling average without storing every historical sample."""
    if previous_count <= 0:
        return round(float(new_score), 2)
    total = (previous_avg * previous_count) + float(new_score)
    return round(total / (previous_count + 1), 2)


def record_progress_event(
    db: Optional[Session],
    user_id: int,
    topic: str,
    document_id: Optional[int] = None,
    increment_questions: int = 0,
    increment_sessions: int = 0,
    quiz_score: Optional[float] = None,
) -> Optional[StudyProgress]:
    """Upsert topic-level StudyProgress metrics in MySQL safely."""
    if db is None or not hasattr(db, "execute"):
        return None

    cleaned_topic = (topic or "General Study").strip()[:200] or "General Study"
    now = datetime.now(timezone.utc)

    try:
        stmt = select(StudyProgress).where(
            StudyProgress.user_id == user_id,
            StudyProgress.topic == cleaned_topic,
        )
        record = db.execute(stmt).scalar_one_or_none()

        if record is None:
            record = StudyProgress(
                user_id=user_id,
                document_id=document_id,
                topic=cleaned_topic,
                study_sessions_count=max(0, increment_sessions),
                questions_asked_count=max(0, increment_questions),
                quizzes_completed_count=1 if quiz_score is not None else 0,
                average_quiz_score=round(float(quiz_score), 2)
                if quiz_score is not None
                else 0.0,
                last_studied_at=now,
            )
            db.add(record)
        else:
            if document_id is not None and record.document_id is None:
                record.document_id = document_id
            record.study_sessions_count += max(0, increment_sessions)
            record.questions_asked_count += max(0, increment_questions)
            if quiz_score is not None:
                record.average_quiz_score = update_rolling_average(
                    record.average_quiz_score,
                    record.quizzes_completed_count,
                    quiz_score,
                )
                record.quizzes_completed_count += 1
            record.last_studied_at = now

        db.commit()
        db.refresh(record)
        return record
    except Exception as exc:
        logger.warning("Skipping study_progress update: %s", exc)
        if hasattr(db, "rollback"):
            db.rollback()
        return None


def get_student_dashboard(db: Session, current_user: User) -> StudentDashboardResponse:
    """Aggregate document, chat, quiz, flashcard, and topic metrics from MySQL."""
    # 1. Documents
    uploaded_count = int(
        db.execute(
            select(func.count(Document.id)).where(Document.uploaded_by == current_user.id)
        ).scalar_one()
        or 0
    )
    if current_user.role == UserRole.STAFF:
        accessible_count = int(
            db.execute(select(func.count(Document.id))).scalar_one() or 0
        )
    else:
        accessible_count = int(
            db.execute(
                select(func.count(Document.id)).where(
                    or_(
                        Document.uploaded_by == current_user.id,
                        Document.is_shared.is_(True),
                    )
                )
            ).scalar_one()
            or 0
        )

    # 2. Questions asked across user's conversations
    questions_asked = int(
        db.execute(
            select(func.count(Message.id))
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(
                Conversation.user_id == current_user.id,
                Message.role == MessageRole.USER,
            )
        ).scalar_one()
        or 0
    )

    # 3. Topic study progress
    progress_rows = list(
        db.execute(
            select(StudyProgress)
            .where(StudyProgress.user_id == current_user.id)
            .order_by(StudyProgress.last_studied_at.desc(), StudyProgress.id.desc())
        )
        .scalars()
        .all()
    )
    total_sessions = sum(row.study_sessions_count for row in progress_rows)

    # 4. Quiz performance
    completed_quizzes = list(
        db.execute(
            select(QuizSession)
            .where(
                QuizSession.user_id == current_user.id,
                QuizSession.completed_at.is_not(None),
            )
            .order_by(QuizSession.completed_at.desc(), QuizSession.id.desc())
        )
        .scalars()
        .all()
    )
    quizzes_completed = len(completed_quizzes)
    avg_quiz_score = (
        round(
            sum(q.score or 0.0 for q in completed_quizzes) / quizzes_completed,
            2,
        )
        if quizzes_completed > 0
        else 0.0
    )

    # 5. Flashcard mastery
    fc_rows = db.execute(
        select(Flashcard, FlashcardProgress)
        .outerjoin(
            FlashcardProgress,
            (FlashcardProgress.flashcard_id == Flashcard.id)
            & (FlashcardProgress.user_id == current_user.id),
        )
        .where(Flashcard.user_id == current_user.id)
    ).all()

    know_count = 0
    review_again_count = 0
    new_count = 0
    for _, prog in fc_rows:
        st = prog.status if prog else FlashcardStatus.NEW
        if st == FlashcardStatus.KNOW:
            know_count += 1
        elif st == FlashcardStatus.REVIEW_AGAIN:
            review_again_count += 1
        else:
            new_count += 1
    total_cards = len(fc_rows)
    mastery_pct = (
        round((know_count / total_cards) * 100.0, 2) if total_cards > 0 else 0.0
    )

    # 6. Recent conversations
    conv_rows = db.execute(
        select(Conversation, func.count(Message.id))
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == current_user.id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .limit(5)
    ).all()

    return StudentDashboardResponse(
        total_uploaded_documents=uploaded_count,
        total_accessible_documents=accessible_count,
        total_questions_asked=questions_asked,
        total_study_sessions=total_sessions,
        quizzes_completed=quizzes_completed,
        average_quiz_score=avg_quiz_score,
        flashcard_mastery=FlashcardMasterySchema(
            total=total_cards,
            know_count=know_count,
            review_again_count=review_again_count,
            new_count=new_count,
            mastery_percentage=mastery_pct,
        ),
        topic_progress=[
            TopicProgressSchema.model_validate(row) for row in progress_rows
        ],
        recent_conversations=[
            RecentConversationSchema(
                id=conv.id,
                title=conv.title,
                message_count=int(msg_count),
                updated_at=conv.updated_at,
            )
            for conv, msg_count in conv_rows
        ],
        recent_quizzes=[
            RecentQuizSchema(
                id=q.id,
                topic=q.topic,
                difficulty=q.difficulty.value,
                question_type=q.question_type.value,
                score=q.score,
                completed_at=q.completed_at,
            )
            for q in completed_quizzes[:5]
        ],
    )
