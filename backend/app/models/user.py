"""User account and role ORM model."""

import enum
from typing import TYPE_CHECKING, List

from sqlalchemy import Boolean, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.document import Document
    from app.models.progress import Flashcard, FlashcardProgress, StudyProgress
    from app.models.quiz import QuizAnswer, QuizSession
    from app.models.review import ReviewDecision, ReviewQueue


class UserRole(str, enum.Enum):
    """Supported application roles for authorization."""

    STUDENT = "student"
    STAFF = "staff"


class User(TimestampMixin, Base):
    """Registered student or faculty/staff account stored in MySQL."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        default=UserRole.STUDENT,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    documents: Mapped[List["Document"]] = relationship(
        back_populates="uploader",
        cascade="all, delete-orphan",
    )
    conversations: Mapped[List["Conversation"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    quiz_sessions: Mapped[List["QuizSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    quiz_answers: Mapped[List["QuizAnswer"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    flashcards: Mapped[List["Flashcard"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    flashcard_progress: Mapped[List["FlashcardProgress"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    study_progress: Mapped[List["StudyProgress"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    review_items: Mapped[List["ReviewQueue"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    review_decisions: Mapped[List["ReviewDecision"]] = relationship(
        back_populates="reviewer",
        cascade="all, delete-orphan",
    )
