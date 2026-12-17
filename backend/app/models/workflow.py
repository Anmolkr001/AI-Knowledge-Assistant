"""Persistent MySQL checkpoint record for LangGraph RAG workflow executions."""

from typing import Any, Optional

from sqlalchemy import Boolean, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import TimestampMixin


class WorkflowCheckpoint(TimestampMixin, Base):
    """Stores serialized LangGraph workflow state and node execution trace in MySQL."""

    __tablename__ = "workflow_checkpoints"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    thread_id: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    conversation_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    classification: Mapped[str] = mapped_column(String(50), nullable=False)
    nodes_executed: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    escalated_to_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    state_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
