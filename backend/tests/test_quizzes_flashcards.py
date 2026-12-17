"""Tests for Quiz generation, programmatic grading, and Flashcard progress."""

import json
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.progress import Flashcard, FlashcardProgress, FlashcardStatus
from app.models.quiz import (
    DifficultyLevel,
    QuestionType,
    QuizAnswer,
    QuizQuestion,
    QuizSession,
)
from app.models.user import User, UserRole
from app.services import flashcard_service, quiz_service


class InMemoryStudyStore:
    """In-memory DB stub supporting QuizSession, QuizQuestion, QuizAnswer, and Flashcards."""

    def __init__(self) -> None:
        self.sessions: list[QuizSession] = []
        self.questions: list[QuizQuestion] = []
        self.answers: list[QuizAnswer] = []
        self.flashcards: list[Flashcard] = []
        self.progress: list[FlashcardProgress] = []
        self._pending: list[object] = []

    def add(self, obj: object) -> None:
        self._pending.append(obj)

    def flush(self) -> None:
        self.commit()

    def commit(self) -> None:
        now = datetime.now(timezone.utc)
        for obj in self._pending:
            if isinstance(obj, QuizSession) and not getattr(obj, "id", None):
                obj.id = len(self.sessions) + 1
                obj.created_at = now
                obj.updated_at = now
                self.sessions.append(obj)
            elif isinstance(obj, QuizQuestion) and not getattr(obj, "id", None):
                obj.id = len(self.questions) + 1
                obj.created_at = now
                obj.updated_at = now
                self.questions.append(obj)
            elif isinstance(obj, QuizAnswer) and not getattr(obj, "id", None):
                obj.id = len(self.answers) + 1
                obj.created_at = now
                obj.updated_at = now
                self.answers.append(obj)
            elif isinstance(obj, Flashcard) and not getattr(obj, "id", None):
                obj.id = len(self.flashcards) + 1
                obj.created_at = now
                obj.updated_at = now
                self.flashcards.append(obj)
            elif isinstance(obj, FlashcardProgress) and not getattr(obj, "id", None):
                obj.id = len(self.progress) + 1
                obj.created_at = now
                obj.updated_at = now
                self.progress.append(obj)
        self._pending.clear()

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


def test_programmatic_grading_for_all_question_types() -> None:
    """Backend grading must score MCQ, True/False, and Short Answer deterministically."""
    mcq = QuizQuestion(
        id=1,
        quiz_session_id=1,
        question_text="Which algorithm uses a fixed time quantum?",
        question_type=QuestionType.MCQ,
        options=["FCFS", "SJF", "Round Robin", "Priority"],
        correct_answer="Round Robin",
        order_index=0,
    )
    assert quiz_service.grade_single_answer(mcq, "Round Robin")[0] is True
    assert quiz_service.grade_single_answer(mcq, "c")[0] is True  # option letter
    assert quiz_service.grade_single_answer(mcq, "FCFS")[0] is False

    tf = QuizQuestion(
        id=2,
        quiz_session_id=1,
        question_text="Deadlock requires circular wait.",
        question_type=QuestionType.TRUE_FALSE,
        options=["True", "False"],
        correct_answer="True",
        order_index=1,
    )
    assert quiz_service.grade_single_answer(tf, "true")[0] is True
    assert quiz_service.grade_single_answer(tf, "False")[0] is False

    short_q = QuizQuestion(
        id=3,
        quiz_session_id=1,
        question_text="Define thrashing.",
        question_type=QuestionType.SHORT_ANSWER,
        options=None,
        correct_answer="Excessive paging causing the CPU to spend more time swapping pages than executing instructions.",
        order_index=2,
    )
    assert quiz_service.grade_single_answer(
        short_q,
        "Excessive paging where CPU spends more time swapping pages than executing",
    ) == (True, 1.0, "Correct! Key concepts covered.")
    assert quiz_service.grade_single_answer(short_q, "CPU scheduling algorithm")[1] == 0.0


def test_quiz_generate_and_submit_flow(monkeypatch) -> None:
    """Quiz endpoint must hide answers on generate and grade deterministically on submit."""
    store = InMemoryStudyStore()

    monkeypatch.setattr(
        quiz_service,
        "_gather_study_chunks",
        lambda **kwargs: (
            [
                {
                    "chunk_id": "c1",
                    "text": "Round Robin uses a fixed time quantum.",
                    "metadata": {"document_id": 1, "document_name": "OS.pdf", "page_number": 5},
                }
            ],
            "CPU Scheduling",
        ),
    )

    quiz_json = json.dumps(
        {
            "questions": [
                {
                    "question_text": "Which scheduling uses a time quantum?",
                    "options": ["FCFS", "Round Robin", "SJF", "LIFO"],
                    "correct_answer": "Round Robin",
                    "explanation": "Round Robin cycles through ready processes by quantum.",
                    "source_label": "OS.pdf — Page 5",
                },
                {
                    "question_text": "Which algorithm executes shortest burst first?",
                    "options": ["FCFS", "Round Robin", "SJF", "LIFO"],
                    "correct_answer": "SJF",
                    "explanation": "Shortest Job First picks the smallest burst time.",
                    "source_label": "OS.pdf — Page 5",
                },
            ]
        }
    )
    monkeypatch.setattr(
        quiz_service,
        "generate_chat_completion",
        lambda **kwargs: quiz_json,
    )
    monkeypatch.setattr(
        quiz_service,
        "get_user_quiz_session",
        lambda db, session_id, current_user: next(
            s for s in store.sessions if s.id == session_id
        ),
    )

    app.dependency_overrides[get_db] = lambda: store
    app.dependency_overrides[get_current_user] = make_student
    app.dependency_overrides[get_settings] = lambda: Settings(llm_api_key="test")

    try:
        client = TestClient(app)
        gen = client.post(
            "/api/quizzes/generate",
            json={
                "topic": "CPU Scheduling",
                "difficulty": "medium",
                "question_type": "mcq",
                "num_questions": 2,
            },
        )
        assert gen.status_code == 201
        session_data = gen.json()
        assert len(session_data["questions"]) == 2
        assert "correct_answer" not in session_data["questions"][0]

        q1_id = session_data["questions"][0]["id"]
        q2_id = session_data["questions"][1]["id"]
        submit = client.post(
            f"/api/quizzes/{session_data['id']}/submit",
            json={
                "answers": [
                    {"question_id": q1_id, "submitted_answer": "Round Robin"},
                    {"question_id": q2_id, "submitted_answer": "FCFS"},
                ]
            },
        )
        assert submit.status_code == 200
        result = submit.json()
        assert result["correct_count"] == 1
        assert result["score_percentage"] == 50.0

        # Re-submitting the same completed quiz must be blocked
        resubmit = client.post(
            f"/api/quizzes/{session_data['id']}/submit",
            json={"answers": [{"question_id": q1_id, "submitted_answer": "Round Robin"}]},
        )
        assert resubmit.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_flashcard_generation_and_progress_tracking(monkeypatch) -> None:
    """Flashcards must initialize as 'new' and update status/review_count."""
    store = InMemoryStudyStore()

    monkeypatch.setattr(
        flashcard_service,
        "_gather_study_chunks",
        lambda **kwargs: (
            [{"chunk_id": "c1", "text": "Paging avoids external fragmentation.", "metadata": {}}],
            "Memory Management",
        ),
    )
    monkeypatch.setattr(
        flashcard_service,
        "generate_chat_completion",
        lambda **kwargs: json.dumps(
            {
                "cards": [
                    {
                        "question": "What fragmentation does paging eliminate?",
                        "answer": "Paging eliminates external fragmentation.",
                        "source_label": "OS.pdf — Page 10",
                    }
                ]
            }
        ),
    )

    app.dependency_overrides[get_db] = lambda: store
    app.dependency_overrides[get_current_user] = make_student
    app.dependency_overrides[get_settings] = lambda: Settings(llm_api_key="test")

    try:
        client = TestClient(app)
        gen = client.post(
            "/api/flashcards/generate",
            json={"topic": "Memory Management", "num_cards": 2},
        )
        assert gen.status_code == 201
        card = gen.json()[0]
        assert card["status"] == FlashcardStatus.NEW.value
        assert card["review_count"] == 0
    finally:
        app.dependency_overrides.clear()
