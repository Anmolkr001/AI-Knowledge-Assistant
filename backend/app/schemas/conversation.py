"""Pydantic schemas for conversation management and stored chat messages."""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.conversation import MessageRole


class ConversationCreateRequest(BaseModel):
    """Payload to start a new isolated chat conversation."""

    title: Optional[str] = Field(default=None, max_length=255)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ConversationRenameRequest(BaseModel):
    """Payload to rename an existing conversation."""

    title: str = Field(..., min_length=1, max_length=255)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Conversation title cannot be empty.")
        return cleaned


class MessageResponse(BaseModel):
    """Persisted user prompt or AI assistant response with citations."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: MessageRole
    content: str
    citations: Optional[List[dict[str, Any]]] = None
    is_grounded: bool
    confidence_score: Optional[float] = None
    created_at: datetime


class ConversationSummaryResponse(BaseModel):
    """Sidebar conversation list item."""

    id: int
    title: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(BaseModel):
    """Full conversation thread with ordered chat history."""

    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: List[MessageResponse] = Field(default_factory=list)


class ConversationDeleteResponse(BaseModel):
    """Confirmation after deleting a conversation."""

    message: str
    conversation_id: int
