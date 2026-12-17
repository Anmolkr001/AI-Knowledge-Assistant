"""Human review queue and faculty decision ORM models."""

import enum
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.conversation import Message
    from app.models.user import User


class ReviewStatus(str, enum.Enum):
    """Workflow status of a flagged AI response in the review queue."""

    PENDING = "pending"
    APPROVED = "approved"
    CORRECTED = "corrected"
    REJECTED = "rejected"


class ReviewQueue(TimestampMixin, Base):
    """Low-confidence or unverifiable AI answers escalated for faculty review."""

    __tablename__ = "review_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("messages.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    ai_answer: Mapped[str] = mapped_column(Text, nullable=False)
    failure_reason: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        default=ReviewStatus.PENDING,
        index=True,
        nullable=False,
    )

    message: Mapped[Optional["Message"]] = relationship(back_populates="review_items")
    user: Mapped["User"] = relationship(back_populates="review_items")
    decisions: Mapped[List["ReviewDecision"]] = relationship(
        back_populates="review_item",
        cascade="all, delete-orphan",
    )


class ReviewDecision(TimestampMixin, Base):
    """Audit record of a faculty/staff review action on a queued AI answer."""

    __tablename__ = "review_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_queue_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("review_queue.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    reviewer_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    decision: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, values_callable=lambda enum_cls: [e.value for e in enum_cls]),
        nullable=False,
    )
    corrected_answer: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    review_item: Mapped["ReviewQueue"] = relationship(back_populates="decisions")
    reviewer: Mapped["User"] = relationship(back_populates="review_decisions")
