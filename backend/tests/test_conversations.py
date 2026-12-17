"""Unit and API tests for conversation history, isolation, and follow-up rewriting."""

from datetime import datetime, timezone

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.conversation import Conversation, Message, MessageRole
from app.models.user import User, UserRole
from app.services import conversation_service, query_rewrite_service, rag_service


class InMemoryConversationStore:
    """Minimal in-memory conversation + message store for offline API testing."""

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

    def delete(self, obj: object) -> None:
        if isinstance(obj, Conversation):
            self.conversations = [c for c in self.conversations if c.id != obj.id]
            self.messages = [m for m in self.messages if m.conversation_id != obj.id]


def make_user(user_id: int) -> User:
    return User(
        id=user_id,
        full_name=f"Student {user_id}",
        email=f"student{user_id}@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )


def test_follow_up_detection_and_rewriting(monkeypatch) -> None:
    """Follow-up questions with pronouns or elliptical phrasing must be rewritten."""
    prior = [
        Message(
            id=1,
            conversation_id=1,
            role=MessageRole.USER,
            content="What is Round Robin CPU scheduling?",
            is_grounded=True,
        ),
        Message(
            id=2,
            conversation_id=1,
            role=MessageRole.ASSISTANT,
            content="Round Robin assigns a fixed time quantum to each ready process.",
            is_grounded=True,
        ),
    ]

    assert query_rewrite_service.is_follow_up_question("What are its disadvantages?", prior) is True
    assert query_rewrite_service.is_follow_up_question("Explain more", prior) is True
    assert (
        query_rewrite_service.is_follow_up_question(
            "What are the four Coffman conditions for deadlock in operating systems?",
            prior,
        )
        is False
    )

    monkeypatch.setattr(
        query_rewrite_service,
        "generate_chat_completion",
        lambda **kwargs: "What are the disadvantages of Round Robin CPU scheduling?",
    )
    rewritten, was_rewritten = query_rewrite_service.rewrite_follow_up_question(
        settings=Settings(llm_api_key="test"),
        question="What are its disadvantages?",
        recent_messages=prior,
    )
    assert was_rewritten is True
    assert "Round Robin" in rewritten


def test_conversation_crud_isolation_and_multi_turn_follow_up(monkeypatch) -> None:
    """Conversations must isolate users and persist multi-turn follow-up context."""
    store = InMemoryConversationStore()
    user1 = make_user(1)
    user2 = make_user(2)
    active_user = {"current": user1}

    def fake_list(db, current_user: User):
        convs = [c for c in store.conversations if c.user_id == current_user.id]
        return [
            (c, len([m for m in store.messages if m.conversation_id == c.id]))
            for c in reversed(convs)
        ]

    def fake_get_conv(db, conversation_id: int, current_user: User):
        conv = next((c for c in store.conversations if c.id == conversation_id), None)
        if conv is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        if conv.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Forbidden")
        return conv

    def fake_get_msgs(db, conversation_id: int, limit=None):
        msgs = [m for m in store.messages if m.conversation_id == conversation_id]
        if limit is not None:
            return msgs[-limit:]
        return msgs

    from app.api import conversations as conv_api

    for mod in (conversation_service, rag_service, conv_api):
        if hasattr(mod, "list_user_conversations"):
            monkeypatch.setattr(mod, "list_user_conversations", fake_list)
        if hasattr(mod, "get_user_conversation"):
            monkeypatch.setattr(mod, "get_user_conversation", fake_get_conv)
        if hasattr(mod, "get_conversation_messages"):
            monkeypatch.setattr(mod, "get_conversation_messages", fake_get_msgs)

    recorded_queries: list[str] = []

    def fake_retrieve(**kwargs):
        recorded_queries.append(kwargs["query"])
        return [
            {
                "chunk_id": "uid-1::chunk_0",
                "text": "Paging divides physical memory into fixed-size frames.",
                "similarity_score": 0.9,
                "distance": 0.1,
                "metadata": {
                    "document_id": 1,
                    "document_name": "OS Notes.pdf",
                    "original_filename": "OS Notes.pdf",
                    "page_number": 22,
                    "chunk_index": 0,
                },
            }
        ], {
            "candidate_count": 1,
            "accepted_count": 1,
            "threshold_used": 0.25,
            "top_similarity": 0.9,
        }

    monkeypatch.setattr(rag_service, "retrieve_relevant_chunks", fake_retrieve)
    monkeypatch.setattr(
        query_rewrite_service,
        "generate_chat_completion",
        lambda **kwargs: "What are the disadvantages of paging in memory management?",
    )
    monkeypatch.setattr(
        rag_service,
        "generate_chat_completion",
        lambda **kwargs: "Paging uses fixed-size frames [Source 1].",
    )

    app.dependency_overrides[get_db] = lambda: store
    app.dependency_overrides[get_current_user] = lambda: active_user["current"]
    app.dependency_overrides[get_settings] = lambda: Settings(llm_api_key="test")

    try:
        client = TestClient(app)

        # 1. Create conversation and ask initial question
        conv_res = client.post("/api/conversations", json={"title": "OS Memory Study"})
        assert conv_res.status_code == 201
        conv_id = conv_res.json()["id"]

        turn1 = client.post(
            "/api/chat/ask",
            json={"conversation_id": conv_id, "question": "What is paging in OS?"},
        )
        assert turn1.status_code == 200
        assert turn1.json()["is_follow_up"] is False

        # 2. Ask follow-up question in same conversation
        turn2 = client.post(
            "/api/chat/ask",
            json={"conversation_id": conv_id, "question": "What are its disadvantages?"},
        )
        assert turn2.status_code == 200
        assert turn2.json()["is_follow_up"] is True
        assert "paging" in turn2.json()["rewritten_question"].lower()
        assert "paging" in recorded_queries[-1].lower()

        # 3. Verify 4 messages saved in chronological order
        detail = client.get(f"/api/conversations/{conv_id}")
        assert detail.status_code == 200
        assert len(detail.json()["messages"]) == 4

        # 4. Rename conversation
        renamed = client.patch(
            f"/api/conversations/{conv_id}",
            json={"title": "Paging & Virtual Memory"},
        )
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Paging & Virtual Memory"

        # 5. User 2 cannot access or delete User 1's conversation
        active_user["current"] = user2
        assert client.get(f"/api/conversations/{conv_id}").status_code == 403
        assert client.delete(f"/api/conversations/{conv_id}").status_code == 403
        assert client.get("/api/conversations").json() == []

        # 6. User 1 deletes conversation cleanly
        active_user["current"] = user1
        assert client.delete(f"/api/conversations/{conv_id}").status_code == 200
        assert client.get("/api/conversations").json() == []
    finally:
        app.dependency_overrides.clear()
