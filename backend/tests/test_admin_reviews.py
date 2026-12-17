"""Tests for Staff-only Admin Dashboard endpoints and Human Review Queue."""

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.review import ReviewStatus
from app.models.user import User, UserRole
from app.schemas.admin import AdminOverviewResponse, ReviewDecisionResponse, ReviewQueueItemResponse


def make_student() -> User:
    return User(
        id=1,
        full_name="Student One",
        email="student@example.com",
        hashed_password="x",
        role=UserRole.STUDENT,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )


def make_staff() -> User:
    return User(
        id=2,
        full_name="Dr. Faculty",
        email="faculty@example.com",
        hashed_password="x",
        role=UserRole.STAFF,
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )


def test_admin_routes_enforce_staff_rbac(monkeypatch) -> None:
    """Students must receive 403 on all /api/admin and /api/reviews/queue endpoints."""
    active_user = {"current": make_student()}

    from app.api import admin as admin_api
    from app.api import reviews as reviews_api

    monkeypatch.setattr(
        admin_api,
        "get_admin_overview",
        lambda db, settings: AdminOverviewResponse(
            total_users=2,
            total_students=1,
            total_staff=1,
            total_documents=4,
            completed_documents=4,
            failed_documents=0,
            vector_chunks_indexed=12,
            total_conversations=3,
            total_messages=8,
            grounded_answers=3,
            ungrounded_answers=1,
            grounded_rate_percentage=75.0,
            total_quizzes_completed=2,
            average_quiz_score=85.0,
            pending_reviews=1,
            total_workflow_runs=4,
            total_workflow_retries=1,
        ),
    )
    monkeypatch.setattr(reviews_api, "list_review_queue", lambda db, status_filter=None: [])

    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = lambda: active_user["current"]
    app.dependency_overrides[get_settings] = lambda: Settings()

    try:
        client = TestClient(app)

        # Student denied
        assert client.get("/api/admin/overview").status_code == 403
        assert client.get("/api/admin/users").status_code == 403
        assert client.get("/api/admin/documents").status_code == 403
        assert client.get("/api/reviews/queue").status_code == 403

        # Staff authorized
        active_user["current"] = make_staff()
        ov = client.get("/api/admin/overview")
        assert ov.status_code == 200
        assert ov.json()["grounded_rate_percentage"] == 75.0
        assert client.get("/api/reviews/queue").status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_review_decision_and_flag_endpoints(monkeypatch) -> None:
    """Students can flag AI responses and staff can approve/correct/reject them."""
    now = datetime.now(timezone.utc)
    active_user = {"current": make_student()}

    from app.api import reviews as reviews_api

    monkeypatch.setattr(
        reviews_api,
        "flag_message_for_review",
        lambda db, current_user, message_id, reason: ReviewQueueItemResponse(
            id=10,
            message_id=message_id,
            user_id=current_user.id,
            student_email=current_user.email,
            question_text="What is thrashing?",
            ai_answer="Thrashing occurs when paging overhead dominates CPU time.",
            failure_reason=f"User flagged: {reason}",
            status=ReviewStatus.PENDING,
            created_at=now,
            updated_at=now,
            decisions=[],
        ),
    )

    monkeypatch.setattr(
        reviews_api,
        "submit_review_decision",
        lambda db, review_id, staff_user, payload: ReviewQueueItemResponse(
            id=review_id,
            message_id=5,
            user_id=1,
            student_email="student@example.com",
            question_text="What is thrashing?",
            ai_answer="Thrashing occurs when paging overhead dominates CPU time.",
            failure_reason="User flagged: Check citation",
            status=ReviewStatus(payload.decision),
            created_at=now,
            updated_at=now,
            decisions=[
                ReviewDecisionResponse(
                    id=1,
                    review_queue_id=review_id,
                    reviewer_id=staff_user.id,
                    decision=ReviewStatus(payload.decision),
                    corrected_answer=payload.corrected_answer,
                    notes=payload.notes,
                    created_at=now,
                )
            ],
        ),
    )

    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[get_current_user] = lambda: active_user["current"]

    try:
        client = TestClient(app)

        flag_res = client.post(
            "/api/reviews/flag",
            json={"message_id": 5, "reason": "Missing page reference"},
        )
        assert flag_res.status_code == 201
        assert flag_res.json()["status"] == "pending"

        # Student cannot submit a review decision
        assert (
            client.post(
                "/api/reviews/10/decision",
                json={"decision": "approved", "notes": "Looks good"},
            ).status_code
            == 403
        )

        # Staff approves or corrects
        active_user["current"] = make_staff()
        dec_res = client.post(
            "/api/reviews/10/decision",
            json={
                "decision": "corrected",
                "corrected_answer": "Thrashing happens when excessive page faults keep the disk busy.",
                "notes": "Clarified definition for exam prep",
            },
        )
        assert dec_res.status_code == 200
        assert dec_res.json()["status"] == "corrected"
        assert len(dec_res.json()["decisions"]) == 1
    finally:
        app.dependency_overrides.clear()
