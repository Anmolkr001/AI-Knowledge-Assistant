"""Conversation CRUD API routes with strict user isolation."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreateRequest,
    ConversationDeleteResponse,
    ConversationDetailResponse,
    ConversationRenameRequest,
    ConversationSummaryResponse,
    MessageResponse,
)
from app.services.conversation_service import (
    create_conversation,
    delete_conversation,
    get_conversation_messages,
    get_user_conversation,
    list_user_conversations,
    rename_conversation,
)

router = APIRouter(prefix="/conversations", tags=["Conversations"])


@router.post(
    "",
    response_model=ConversationSummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new chat conversation",
)
def create_new_conversation(
    payload: ConversationCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationSummaryResponse:
    """Create a new isolated conversation owned by the current user."""
    conv = create_conversation(db=db, current_user=current_user, title=payload.title)
    return ConversationSummaryResponse(
        id=conv.id,
        title=conv.title,
        message_count=0,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get(
    "",
    response_model=List[ConversationSummaryResponse],
    summary="List conversations for the authenticated user",
)
def list_conversations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[ConversationSummaryResponse]:
    """Return all conversations owned by the authenticated user."""
    rows = list_user_conversations(db=db, current_user=current_user)
    return [
        ConversationSummaryResponse(
            id=conv.id,
            title=conv.title,
            message_count=msg_count,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )
        for conv, msg_count in rows
    ]


@router.get(
    "/{conversation_id}",
    response_model=ConversationDetailResponse,
    summary="Retrieve a conversation and its full message history",
)
def get_conversation_detail(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationDetailResponse:
    """Return conversation metadata and chronological messages with citations."""
    conv = get_user_conversation(
        db=db, conversation_id=conversation_id, current_user=current_user
    )
    messages = get_conversation_messages(db=db, conversation_id=conv.id)
    return ConversationDetailResponse(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=[MessageResponse.model_validate(m) for m in messages],
    )


@router.patch(
    "/{conversation_id}",
    response_model=ConversationSummaryResponse,
    summary="Rename a conversation",
)
def rename_user_conversation(
    conversation_id: int,
    payload: ConversationRenameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationSummaryResponse:
    """Rename an owned conversation."""
    conv = rename_conversation(
        db=db,
        conversation_id=conversation_id,
        current_user=current_user,
        new_title=payload.title,
    )
    messages = get_conversation_messages(db=db, conversation_id=conv.id)
    return ConversationSummaryResponse(
        id=conv.id,
        title=conv.title,
        message_count=len(messages),
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.delete(
    "/{conversation_id}",
    response_model=ConversationDeleteResponse,
    summary="Delete a conversation and all of its messages",
)
def remove_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConversationDeleteResponse:
    """Delete an owned conversation."""
    deleted = delete_conversation(
        db=db, conversation_id=conversation_id, current_user=current_user
    )
    return ConversationDeleteResponse(
        message="Conversation deleted successfully.",
        conversation_id=deleted.id,
    )
