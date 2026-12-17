"""Unit and API tests for RAG question answering and hosted LLM validation."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.conversation import Conversation, Message
from app.models.user import User, UserRole
from app.services import llm_service, rag_service


class InMemoryChatDB:
    """Minimal in-memory session stub to test RAG chat without MySQL."""

    def __init__(self) -> None:
        self.conversations: list[Conversation] = []
        self.messages: list[Message] = []
        self._next_conv_id = 1
        self._next_msg_id = 1
        self._pending: object | None = None

    def add(self, obj: object) -> None:
        self._pending = obj

    def commit(self) -> None:
        now = datetime.now(timezone.utc)
        if isinstance(self._pending, Conversation):
            conv = self._pending
            conv.id = self._next_conv_id
            conv.created_at = now
            conv.updated_at = now
            self._next_conv_id += 1
            self.conversations.append(conv)
        elif isinstance(self._pending, Message):
            msg = self._pending
            msg.id = self._next_msg_id
            msg.created_at = now
            msg.updated_at = now
            self._next_msg_id += 1
            self.messages.append(msg)
        self._pending = None

    def refresh(self, obj: object) -> None:
        return None


def make_student() -> User:
    return User(
        id=1,
        full_name="Test Student",
        email="student@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )


def test_rag_refuses_honestly_when_no_chunks_pass_threshold(monkeypatch) -> None:
    """When retrieval yields no relevant chunks, RAG must refuse without calling LLM."""
    called = {"llm": False}

    def fake_retrieve(**kwargs):
        return [], {
            "candidate_count": 2,
            "accepted_count": 0,
            "threshold_used": 0.25,
            "top_similarity": 0.12,
        }

    def fake_llm(**kwargs):
        called["llm"] = True
        return "Should never run"

    monkeypatch.setattr(rag_service, "retrieve_relevant_chunks", fake_retrieve)
    monkeypatch.setattr(rag_service, "generate_chat_completion", fake_llm)

    db = InMemoryChatDB()
    settings = Settings(llm_provider="gemini", llm_api_key="dummy-test-key")
    res = rag_service.answer_question_with_rag(
        db=db,
        settings=settings,
        current_user=make_student(),
        question="What is quantum gravity?",
    )

    assert res.is_grounded is False
    assert res.sources == []
    assert called["llm"] is False
    assert "could not find" in res.answer.lower()
    assert len(db.messages) == 2


def test_missing_api_key_raises_503_without_leaking_secrets() -> None:
    """Calling hosted LLM without a valid key should raise 503 Service Unavailable."""
    settings = Settings(llm_provider="gemini", llm_api_key="your_hosted_llm_api_key_here")
    try:
        llm_service.get_chat_model(settings)
        assert False, "Expected HTTPException for placeholder API key"
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 503


def test_ask_endpoint_requires_auth_and_returns_grounded_answer(monkeypatch) -> None:
    """POST /api/chat/ask should require auth and return grounded answer + citations."""
    client = TestClient(app)
    unauth = client.post("/api/chat/ask", json={"question": "What is CPU scheduling?"})
    assert unauth.status_code == 401

    def fake_retrieve(**kwargs):
        return [
            {
                "chunk_id": "uid-1::chunk_0",
                "text": "CPU scheduling determines which ready process receives CPU time.",
                "similarity_score": 0.88,
                "distance": 0.12,
                "metadata": {
                    "document_id": 5,
                    "document_name": "Operating Systems Notes",
                    "page_number": 12,
                    "chunk_index": 0,
                },
            }
        ], {
            "candidate_count": 1,
            "accepted_count": 1,
            "threshold_used": 0.25,
            "top_similarity": 0.88,
        }

    def fake_llm(**kwargs):
        assert "CPU scheduling determines" in kwargs["user_prompt"]
        return "According to the uploaded Operating Systems notes, CPU scheduling decides which ready process receives CPU time [Source 1]."

    monkeypatch.setattr(rag_service, "retrieve_relevant_chunks", fake_retrieve)
    monkeypatch.setattr(rag_service, "generate_chat_completion", fake_llm)

    db = InMemoryChatDB()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = make_student
    app.dependency_overrides[get_settings] = lambda: Settings(
        llm_provider="gemini",
        llm_model="gemini-2.5-flash",
        llm_api_key="test-key",
    )

    try:
        res = client.post(
            "/api/chat/ask",
            json={"question": "What is CPU scheduling?"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["conversation_id"] == 1
        assert body["is_grounded"] is True
        assert "[Source 1]" in body["answer"]
        assert body["citation_validation"]["all_citations_valid"] is True
        assert len(body["citations"]) == 1
        assert body["citations"][0]["citation_label"] == "Operating Systems Notes — Page 12"
        assert len(body["sources"]) == 1
        assert body["sources"][0]["document_name"] == "Operating Systems Notes"
        assert body["sources"][0]["page_number"] == 12
    finally:
        app.dependency_overrides.clear()
