"""Retrieval-Augmented Generation (RAG) service orchestrated by LangGraph."""

import logging
from typing import Any, List, Optional

from sqlalchemy.orm import Session

from app.config import Settings
from app.graph.workflow import run_rag_workflow
from app.models.conversation import MessageRole
from app.models.review import ReviewQueue, ReviewStatus
from app.models.user import User
from app.models.workflow import WorkflowCheckpoint
from app.schemas.chat import (
    AskQuestionResponse,
    CitationSchema,
    CitationValidationSchema,
    RetrievalStatsSchema,
    RetrievedSourceSchema,
)
from app.services.conversation_service import (
    add_message,
    create_conversation,
    derive_conversation_title,
    get_conversation_messages,
    get_user_conversation,
)
from app.services.llm_service import generate_chat_completion
from app.services.progress_service import record_progress_event
from app.services.query_rewrite_service import rewrite_follow_up_question
from app.services.retrieval_service import retrieve_relevant_chunks

logger = logging.getLogger(__name__)


def _to_retrieved_sources(chunks: List[dict[str, Any]]) -> List[RetrievedSourceSchema]:
    """Convert raw ChromaDB matches into API-friendly source previews."""
    sources: List[RetrievedSourceSchema] = []
    for chunk in chunks:
        meta = chunk.get("metadata", {})
        text = (chunk.get("text") or "").strip()
        sources.append(
            RetrievedSourceSchema(
                document_id=int(meta.get("document_id", 0)),
                document_name=str(meta.get("document_name", "Unknown Document")),
                page_number=int(meta.get("page_number", 1)),
                chunk_index=int(meta.get("chunk_index", 0)),
                similarity_score=float(chunk.get("similarity_score", 0.0)),
                rerank_score=(
                    float(chunk["rerank_score"])
                    if chunk.get("rerank_score") is not None
                    else None
                ),
                excerpt=text,
            )
        )
    return sources


def _persist_workflow_checkpoint(
    db: Session,
    user_id: int,
    conversation_id: int,
    state: dict[str, Any],
) -> None:
    """Persist a compact LangGraph execution checkpoint snapshot in MySQL."""
    try:
        nodes_executed = list(state.get("nodes_executed") or [])
        retry_count = nodes_executed.count("retry_step")
        checkpoint = WorkflowCheckpoint(
            thread_id=f"user-{user_id}-conv-{conversation_id}",
            user_id=user_id,
            conversation_id=conversation_id,
            classification=str(state.get("classification", "standalone")),
            nodes_executed=nodes_executed,
            retry_count=retry_count,
            escalated_to_review=bool(state.get("escalated_to_review", False)),
            state_snapshot={
                "effective_query": state.get("effective_query"),
                "is_follow_up": bool(state.get("is_follow_up", False)),
                "retrieval_attempts": int(state.get("retrieval_attempts") or 0),
                "generation_attempts": int(state.get("generation_attempts") or 0),
                "validation_passed": bool(state.get("validation_passed", False)),
                "validation_reason": state.get("validation_reason"),
            },
        )
        db.add(checkpoint)
        db.commit()
    except Exception as exc:
        # Never crash the student's answer if the checkpoint table has not been migrated yet
        logger.warning("Skipping MySQL workflow checkpoint persistence: %s", exc)
        if hasattr(db, "rollback"):
            db.rollback()


def _persist_review_queue_item(
    db: Session,
    user_id: int,
    message_id: int,
    question: str,
    answer: str,
    reason: str,
) -> None:
    """Insert an unverifiable or low-confidence AI answer into MySQL review_queue."""
    try:
        item = ReviewQueue(
            message_id=message_id,
            user_id=user_id,
            question_text=question,
            ai_answer=answer,
            failure_reason=reason[:255],
            status=ReviewStatus.PENDING,
        )
        db.add(item)
        db.commit()
    except Exception as exc:
        logger.warning("Failed to queue answer for human review: %s", exc)
        if hasattr(db, "rollback"):
            db.rollback()


def answer_question_with_rag(
    db: Session,
    settings: Settings,
    current_user: User,
    question: str,
    conversation_id: Optional[int] = None,
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
    top_k: Optional[int] = None,
) -> AskQuestionResponse:
    """Execute the controlled LangGraph RAG workflow and persist state in MySQL."""
    cleaned_question = question.strip()

    if conversation_id is not None:
        conversation = get_user_conversation(
            db=db, conversation_id=conversation_id, current_user=current_user
        )
        recent_messages = get_conversation_messages(
            db=db, conversation_id=conversation.id, limit=6
        )
        if conversation.title == "New Conversation" and not recent_messages:
            conversation.title = derive_conversation_title(cleaned_question)
    else:
        conversation = create_conversation(
            db=db,
            current_user=current_user,
            title=derive_conversation_title(cleaned_question),
        )
        recent_messages = []

    state = run_rag_workflow(
        settings=settings,
        current_user=current_user,
        question=cleaned_question,
        conversation_id=conversation.id,
        recent_messages=recent_messages,
        retriever_fn=retrieve_relevant_chunks,
        llm_fn=generate_chat_completion,
        rewriter_fn=rewrite_follow_up_question,
        document_ids=document_ids,
        subject=subject,
        top_k=top_k,
    )

    stats_dict = state.get("retrieval_stats") or {
        "candidate_count": 0,
        "vector_accepted_count": 0,
        "accepted_count": 0,
        "threshold_used": settings.rag_min_similarity_threshold,
        "rerank_threshold_used": settings.rag_min_rerank_score,
        "top_similarity": 0.0,
        "top_rerank_score": None,
        "rerank_applied": False,
    }
    citations_raw = state.get("citations") or []
    validation_dict = state.get("citation_validation") or {
        "all_citations_valid": True,
        "cited_count": len(citations_raw),
        "fallback_attached": False,
        "invalid_references": [],
    }
    final_answer = str(state.get("final_answer") or "")
    is_grounded = bool(state.get("is_grounded", False))
    is_follow_up = bool(state.get("is_follow_up", False))
    rewritten_question = state.get("rewritten_question")
    escalated_to_review = bool(state.get("escalated_to_review", False))
    nodes_executed = list(state.get("nodes_executed") or [])
    chunks = list(state.get("chunks") or [])

    # Persist user and assistant messages in MySQL
    add_message(
        db=db,
        conversation=conversation,
        role=MessageRole.USER,
        content=cleaned_question,
        citations=None,
        is_grounded=True,
    )
    assistant_msg = add_message(
        db=db,
        conversation=conversation,
        role=MessageRole.ASSISTANT,
        content=final_answer,
        citations=citations_raw,
        is_grounded=is_grounded,
        confidence_score=stats_dict.get("top_rerank_score")
        or stats_dict.get("top_similarity", 0.0),
    )

    if escalated_to_review:
        _persist_review_queue_item(
            db=db,
            user_id=current_user.id,
            message_id=assistant_msg.id,
            question=cleaned_question,
            answer=final_answer,
            reason=str(state.get("review_reason") or "Unverifiable AI answer"),
        )

    _persist_workflow_checkpoint(
        db=db,
        user_id=current_user.id,
        conversation_id=conversation.id,
        state=state,
    )

    record_progress_event(
        db=db,
        user_id=current_user.id,
        topic=subject or conversation.title,
        document_id=document_ids[0] if document_ids and len(document_ids) == 1 else None,
        increment_questions=1,
    )

    return AskQuestionResponse(
        conversation_id=conversation.id,
        message_id=assistant_msg.id,
        question=cleaned_question,
        is_follow_up=is_follow_up,
        rewritten_question=rewritten_question if is_follow_up else None,
        answer=final_answer,
        is_grounded=is_grounded,
        escalated_to_review=escalated_to_review,
        workflow_trace=nodes_executed,
        model_used=f"{settings.llm_provider}:{settings.llm_model}",
        retrieval_stats=RetrievalStatsSchema(**stats_dict),
        citations=[CitationSchema(**c) for c in citations_raw],
        citation_validation=CitationValidationSchema(**validation_dict),
        sources=_to_retrieved_sources(chunks) if is_grounded else [],
    )
