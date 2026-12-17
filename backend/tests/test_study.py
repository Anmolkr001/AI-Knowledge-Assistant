"""Unit and API tests for Study Guide and Placement Interview Practice endpoints."""

import json

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.services import study_service


def make_student() -> User:
    return User(
        id=1,
        full_name="Test Student",
        email="student@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )


def make_doc() -> Document:
    return Document(
        id=1,
        document_uid="uid-os-1",
        title="Operating Systems Unit 3",
        original_filename="OS_Unit3.pdf",
        stored_filename="uid-os-1.pdf",
        file_path="/tmp/uid-os-1.pdf",
        file_type="pdf",
        mime_type="application/pdf",
        file_size_bytes=2048,
        subject="Operating Systems",
        page_count=5,
        chunk_count=3,
        status=DocumentStatus.COMPLETED,
        is_shared=False,
        uploaded_by=1,
    )


def test_study_guide_endpoint_returns_structured_sections(monkeypatch) -> None:
    """POST /api/study/guide must parse structured JSON and attach verified citations."""
    monkeypatch.setattr(
        study_service,
        "get_accessible_document",
        lambda db, document_id, current_user: make_doc(),
    )
    monkeypatch.setattr(
        study_service,
        "get_document_chunks",
        lambda settings, document_uid: [
            {
                "chunk_id": "uid-os-1::chunk_0",
                "text": "Wait time equals turnaround time minus burst time.",
                "metadata": {
                    "document_id": 1,
                    "document_name": "Operating Systems Unit 3",
                    "original_filename": "OS_Unit3.pdf",
                    "page_number": 4,
                    "chunk_index": 0,
                },
            }
        ],
    )

    llm_json = json.dumps(
        {
            "title": "CPU Scheduling Study Guide",
            "chapter_summaries": ["Covers CPU scheduling metrics and algorithms."],
            "important_concepts": [
                {
                    "name": "Waiting Time",
                    "explanation": "Total time spent waiting in the ready queue.",
                }
            ],
            "key_definitions": [
                {
                    "term": "Turnaround Time",
                    "definition": "Completion time minus arrival time.",
                }
            ],
            "important_formulas": ["Waiting Time = Turnaround Time - Burst Time"],
            "revision_notes": ["SJF minimizes average waiting time."],
            "exam_preparation_points": ["Practice Gantt chart problems for FCFS and SJF."],
        }
    )
    monkeypatch.setattr(
        study_service,
        "generate_chat_completion",
        lambda **kwargs: f"```json\n{llm_json}\n```",
    )

    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = make_student
    app.dependency_overrides[get_settings] = lambda: Settings(llm_api_key="test")

    try:
        client = TestClient(app)
        res = client.post("/api/study/guide", json={"document_id": 1})
        assert res.status_code == 200
        body = res.json()
        assert body["title"] == "CPU Scheduling Study Guide"
        assert len(body["important_concepts"]) == 1
        assert len(body["important_formulas"]) == 1
        assert body["citations"][0]["citation_label"] == "OS_Unit3.pdf — Page 4"
    finally:
        app.dependency_overrides.clear()


def test_interview_practice_endpoint_returns_questions_and_answers(monkeypatch) -> None:
    """POST /api/study/interview must return technical & conceptual questions."""
    monkeypatch.setattr(
        study_service,
        "retrieve_relevant_chunks",
        lambda **kwargs: (
            [
                {
                    "chunk_id": "uid-os-1::chunk_1",
                    "text": "Deadlock requires mutual exclusion, hold and wait, no preemption, circular wait.",
                    "similarity_score": 0.91,
                    "metadata": {
                        "document_id": 1,
                        "document_name": "Operating Systems Unit 3",
                        "original_filename": "OS_Unit3.pdf",
                        "page_number": 7,
                        "chunk_index": 1,
                    },
                }
            ],
            {},
        ),
    )

    llm_json = json.dumps(
        {
            "questions": [
                {
                    "category": "technical",
                    "question": "Explain the four Coffman conditions for deadlock.",
                    "model_answer": "Mutual exclusion, hold and wait, no preemption, and circular wait.",
                    "follow_up_questions": ["How does Banker's algorithm prevent deadlock?"],
                    "source_reference": "OS_Unit3.pdf — Page 7",
                }
            ]
        }
    )
    monkeypatch.setattr(
        study_service,
        "generate_chat_completion",
        lambda **kwargs: llm_json,
    )

    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = make_student
    app.dependency_overrides[get_settings] = lambda: Settings(llm_api_key="test")

    try:
        client = TestClient(app)
        res = client.post(
            "/api/study/interview",
            json={"topic": "Deadlocks", "difficulty": "medium", "question_count": 3},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["questions"][0]["category"] == "technical"
        assert len(body["questions"][0]["follow_up_questions"]) == 1
        assert body["citations"][0]["page_number"] == 7
    finally:
        app.dependency_overrides.clear()
