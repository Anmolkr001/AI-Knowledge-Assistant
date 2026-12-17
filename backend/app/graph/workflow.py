"""Compiled LangGraph state machine for controlled RAG execution."""

from typing import Any, Callable, List, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from app.config import Settings
from app.graph.nodes import create_workflow_nodes
from app.graph.state import RAGWorkflowState
from app.models.conversation import Message
from app.models.user import User

_MEMORY_CHECKPOINTER = MemorySaver()


def _route_after_classification(state: RAGWorkflowState) -> str:
    classification = state.get("classification", "standalone")
    if classification in ("prompt_injection", "greeting"):
        return "finalize_response"
    if classification == "follow_up":
        return "rewrite_query"
    return "retrieve_documents"


def _route_after_retrieval(state: RAGWorkflowState) -> str:
    chunks = state.get("chunks") or []
    if chunks:
        return "generate_answer"

    attempts = int(state.get("retrieval_attempts") or 0)
    if attempts < 2:
        return "retry_step"

    stats = state.get("retrieval_stats") or {}
    if int(stats.get("candidate_count") or 0) > 0:
        # Borderline candidates existed in ChromaDB but failed precision/rerank filters
        return "escalate_human_review"

    return "finalize_response"


def _route_after_validation(state: RAGWorkflowState) -> str:
    if state.get("validation_passed"):
        return "finalize_response"

    gen_attempts = int(state.get("generation_attempts") or 0)
    if gen_attempts < 2:
        return "retry_step"

    return "escalate_human_review"


def _route_after_retry(state: RAGWorkflowState) -> str:
    if state.get("retry_target") == "retrieval":
        return "retrieve_documents"
    return "generate_answer"


def build_rag_workflow(
    settings: Settings,
    current_user: User,
    recent_messages: List[Message],
    retriever_fn: Callable[..., tuple[List[dict[str, Any]], dict[str, Any]]],
    llm_fn: Callable[..., str],
    rewriter_fn: Callable[..., tuple[str, bool]],
):
    """Build and compile the 8-node LangGraph RAG StateGraph with checkpointing."""
    nodes = create_workflow_nodes(
        settings=settings,
        current_user=current_user,
        recent_messages=recent_messages,
        retriever_fn=retriever_fn,
        llm_fn=llm_fn,
        rewriter_fn=rewriter_fn,
    )

    graph = StateGraph(RAGWorkflowState)
    for name, fn in nodes.items():
        graph.add_node(name, fn)

    graph.set_entry_point("classify_question")

    graph.add_conditional_edges(
        "classify_question",
        _route_after_classification,
        {
            "finalize_response": "finalize_response",
            "rewrite_query": "rewrite_query",
            "retrieve_documents": "retrieve_documents",
        },
    )
    graph.add_edge("rewrite_query", "retrieve_documents")

    graph.add_conditional_edges(
        "retrieve_documents",
        _route_after_retrieval,
        {
            "generate_answer": "generate_answer",
            "retry_step": "retry_step",
            "escalate_human_review": "escalate_human_review",
            "finalize_response": "finalize_response",
        },
    )

    graph.add_edge("generate_answer", "validate_answer")

    graph.add_conditional_edges(
        "validate_answer",
        _route_after_validation,
        {
            "finalize_response": "finalize_response",
            "retry_step": "retry_step",
            "escalate_human_review": "escalate_human_review",
        },
    )

    graph.add_conditional_edges(
        "retry_step",
        _route_after_retry,
        {
            "retrieve_documents": "retrieve_documents",
            "generate_answer": "generate_answer",
        },
    )

    graph.add_edge("escalate_human_review", "finalize_response")
    graph.add_edge("finalize_response", END)

    return graph.compile(checkpointer=_MEMORY_CHECKPOINTER)


def run_rag_workflow(
    settings: Settings,
    current_user: User,
    question: str,
    conversation_id: int,
    recent_messages: List[Message],
    retriever_fn: Callable[..., tuple[List[dict[str, Any]], dict[str, Any]]],
    llm_fn: Callable[..., str],
    rewriter_fn: Callable[..., tuple[str, bool]],
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
    top_k: Optional[int] = None,
) -> RAGWorkflowState:
    """Execute the compiled LangGraph workflow for a single user question."""
    compiled = build_rag_workflow(
        settings=settings,
        current_user=current_user,
        recent_messages=recent_messages,
        retriever_fn=retriever_fn,
        llm_fn=llm_fn,
        rewriter_fn=rewriter_fn,
    )

    initial_state: RAGWorkflowState = {
        "question": question,
        "conversation_id": conversation_id,
        "document_ids": document_ids,
        "subject": subject,
        "top_k": top_k,
        "nodes_executed": [],
    }
    thread_id = f"user-{current_user.id}-conv-{conversation_id}"
    return compiled.invoke(
        initial_state,
        config={"configurable": {"thread_id": thread_id}},
    )
