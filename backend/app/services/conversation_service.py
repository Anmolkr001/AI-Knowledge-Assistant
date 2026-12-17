"""MySQL persistence and user isolation for chat conversations and messages."""

from datetime import datetime, timezone
from typing import Any, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message, MessageRole
from app.models.user import User


def derive_conversation_title(question: str, max_length: int = 60) -> str:
    """Create a concise conversation title from the opening user question."""
    collapsed = " ".join(question.strip().split())
    if not collapsed:
        return "New Conversation"
    if len(collapsed) <= max_length:
        return collapsed
    return collapsed[: max_length - 3].rstrip() + "..."


def create_conversation(
    db: Session, current_user: User, title: Optional[str] = None
) -> Conversation:
    """Create a new conversation owned by current_user."""
    resolved_title = (title or "").strip() or "New Conversation"
    conversation = Conversation(
        user_id=current_user.id,
        title=resolved_title[:255],
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def list_user_conversations(
    db: Session, current_user: User
) -> List[tuple[Conversation, int]]:
    """Return current_user's conversations with message counts, newest first."""
    stmt = (
        select(Conversation, func.count(Message.id).label("message_count"))
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == current_user.id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    rows = db.execute(stmt).all()
    return [(row[0], int(row[1])) for row in rows]


def get_user_conversation(
    db: Session, conversation_id: int, current_user: User
) -> Conversation:
    """Fetch a conversation and strictly enforce user ownership."""
    stmt = select(Conversation).where(Conversation.id == conversation_id)
    conversation = db.execute(stmt).scalar_one_or_none()
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    if conversation.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this conversation.",
        )
    return conversation


def rename_conversation(
    db: Session, conversation_id: int, current_user: User, new_title: str
) -> Conversation:
    """Update a conversation's title after verifying ownership."""
    conversation = get_user_conversation(db, conversation_id, current_user)
    conversation.title = new_title.strip()[:255]
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conversation)
    return conversation


def delete_conversation(
    db: Session, conversation_id: int, current_user: User
) -> Conversation:
    """Delete an owned conversation and cascade-delete its messages."""
    conversation = get_user_conversation(db, conversation_id, current_user)
    db.delete(conversation)
    db.commit()
    return conversation


def get_conversation_messages(
    db: Session, conversation_id: int, limit: Optional[int] = None
) -> List[Message]:
    """Retrieve messages for a conversation in chronological order."""
    if limit is not None:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.id.desc())
            .limit(limit)
        )
        recent = list(db.execute(stmt).scalars().all())
        recent.reverse()
        return recent

    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.id.asc())
    )
    return list(db.execute(stmt).scalars().all())


def add_message(
    db: Session,
    conversation: Conversation,
    role: MessageRole,
    content: str,
    citations: Optional[List[dict[str, Any]]] = None,
    is_grounded: bool = True,
    confidence_score: Optional[float] = None,
) -> Message:
    """Persist a message inside a conversation and bump conversation timestamp."""
    message = Message(
        conversation_id=conversation.id,
        role=role,
        content=content,
        citations=citations,
        is_grounded=is_grounded,
        confidence_score=confidence_score,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.add(message)
    db.commit()
    db.refresh(message)
    return message
