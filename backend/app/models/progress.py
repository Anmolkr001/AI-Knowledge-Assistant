"""Flashcards, flashcard mastery tracking, and overall study progress models."""

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.document import Document
    from app.models.user import User


class FlashcardStatus(str, enum.Enum):
    """Student recall state for a flashcard."""

    NEW = "new"
    KNOW = "know"
    REVIEW_AGAIN = "review_again"


class Flashcard(TimestampMixin, Base):
    """Generated study flashcard anchored to a source document citation."""

    __tablename__ = "flashcards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    topic: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    source_citation: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    user: Mapped["User"] = relationship(back_populates="flashcards")
    document: Mapped[Optional["Document"]] = relationship(back_populates="flashcards")
    progress_records: Mapped[List["FlashcardProgress"]] = relationship(
        back_populates="flashcard",
        cascade="all, delete-orphan",
    )


class FlashcardProgress(TimestampMixin, Base):
    """Tracks how well a student knows each flashcard."""

    __tablename__ = "flashcard_progress"
    __table_args__ = (
        UniqueConstraint("flashcard_id", "user_id", name="uq_flashcard_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    flashcard_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("flashcards.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[FlashcardStatus] = mapped_column(
        Enum(FlashcardStatus, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        default=FlashcardStatus.NEW,
        nullable=False,
    )
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_reviewed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    flashcard: Mapped["Flashcard"] = relationship(back_populates="progress_records")
    user: Mapped["User"] = relationship(back_populates="flashcard_progress")


class StudyProgress(TimestampMixin, Base):
    """Aggregated learning activity and mastery metrics per user/topic."""

    __tablename__ = "study_progress"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    document_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    topic: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    study_sessions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    questions_asked_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quizzes_completed_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    average_quiz_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_studied_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    user: Mapped["User"] = relationship(back_populates="study_progress")
    document: Mapped[Optional["Document"]] = relationship(back_populates="study_progress")
