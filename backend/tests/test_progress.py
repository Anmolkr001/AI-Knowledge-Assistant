"""Unit and API tests for student progress tracking and dashboard aggregation."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.database import get_db
from app.main import app
from app.models.user import User, UserRole
from app.schemas.progress import (
    FlashcardMasterySchema,
    RecentConversationSchema,
    RecentQuizSchema,
    StudentDashboardResponse,
    TopicProgressSchema,
)
from app.services import progress_service


def make_student() -> User:
    return User(
        id=1,
        full_name="Test Student",
        email="student@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
    )


def test_rolling_average_calculation() -> None:
    """Rolling average must stay exact across multiple quiz attempts."""
    avg1 = progress_service.update_rolling_average(0.0, 0, 80.0)
    avg2 = progress_service.update_rolling_average(avg1, 1, 100.0)
    avg3 = progress_service.update_rolling_average(avg2, 2, 60.0)
    assert avg1 == 80.0
    assert avg2 == 90.0
    assert avg3 == 80.0


def test_progress_dashboard_endpoint_returns_aggregated_metrics(monkeypatch) -> None:
    """GET /api/progress/dashboard must return authenticated student metrics."""
    now = datetime.now(timezone.utc)
    fake_dashboard = StudentDashboardResponse(
        total_uploaded_documents=3,
        total_accessible_documents=5,
        total_questions_asked=14,
        total_study_sessions=6,
        quizzes_completed=2,
        average_quiz_score=85.0,
        flashcard_mastery=FlashcardMasterySchema(
            total=10,
            know_count=7,
            review_again_count=2,
            new_count=1,
            mastery_percentage=70.0,
        ),
        topic_progress=[
            TopicProgressSchema(
                id=1,
                topic="Operating Systems",
                document_id=1,
                study_sessions_count=4,
                questions_asked_count=9,
                quizzes_completed_count=2,
                average_quiz_score=85.0,
                last_studied_at=now,
            )
        ],
        recent_conversations=[
            RecentConversationSchema(
                id=1,
                title="CPU Scheduling Questions",
                message_count=6,
                updated_at=now,
            )
        ],
        recent_quizzes=[
            RecentQuizSchema(
                id=1,
                topic="CPU Scheduling",
                difficulty="medium",
                question_type="mcq",
                score=90.0,
                completed_at=now,
            )
        ],
    )

    from app.api import progress as progress_api

    monkeypatch.setattr(
        progress_api,
        "get_student_dashboard",
        lambda db, current_user: fake_dashboard,
    )

    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = make_student

    try:
        client = TestClient(app)
        res = client.get("/api/progress/dashboard")
        assert res.status_code == 200
        body = res.json()
        assert body["total_uploaded_documents"] == 3
        assert body["total_questions_asked"] == 14
        assert body["average_quiz_score"] == 85.0
        assert body["flashcard_mastery"]["mastery_percentage"] == 70.0
        assert len(body["recent_conversations"]) == 1
    finally:
        app.dependency_overrides.clear()
