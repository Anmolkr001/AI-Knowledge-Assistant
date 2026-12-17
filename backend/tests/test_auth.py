"""Unit and API tests for authentication, JWT tokens, and RBAC."""

from datetime import datetime, timezone
from typing import Optional

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.user import User, UserRole
from app.services import auth_service


class InMemoryUserStore:
    """Minimal in-memory store used to test FastAPI auth routes without MySQL."""

    def __init__(self) -> None:
        self.users: list[User] = []
        self._next_id = 1

    def add(self, user: User) -> None:
        self._pending = user

    def commit(self) -> None:
        if getattr(self, "_pending", None) is not None:
            user = self._pending
            user.id = self._next_id
            user.created_at = datetime.now(timezone.utc)
            user.updated_at = user.created_at
            self._next_id += 1
            self.users.append(user)
            self._pending = None

    def refresh(self, user: User) -> None:
        return None


def make_test_settings() -> Settings:
    """Provide deterministic test settings without reading external secrets."""
    return Settings(
        jwt_secret_key="test-secret-key-for-unit-tests-only-32bytes",
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=30,
        staff_invite_code="TEST-STAFF-CODE",
    )


def test_password_hashing_and_verification() -> None:
    """Bcrypt hashes must verify the original password and reject wrong ones."""
    hashed = auth_service.hash_password("StrongPass123!")
    assert hashed != "StrongPass123!"
    assert auth_service.verify_password("StrongPass123!", hashed) is True
    assert auth_service.verify_password("WrongPass!", hashed) is False


def test_jwt_create_and_decode() -> None:
    """JWT tokens should encode and decode user id, email, and role."""
    settings = make_test_settings()
    user = User(
        id=42,
        full_name="Aarav Sharma",
        email="aarav@example.com",
        hashed_password="hashed",
        role=UserRole.STUDENT,
        is_active=True,
    )
    token, ttl = auth_service.create_access_token(user, settings)
    assert ttl == 1800
    payload = auth_service.decode_access_token(token, settings)
    assert payload["sub"] == "42"
    assert payload["email"] == "aarav@example.com"
    assert payload["role"] == "student"


def test_register_login_me_and_rbac_flow(monkeypatch) -> None:
    """End-to-end auth flow covering registration, login, /me, and staff RBAC."""
    store = InMemoryUserStore()
    test_settings = make_test_settings()

    def fake_get_by_email(db, email: str) -> Optional[User]:
        normalized = email.strip().lower()
        return next((u for u in store.users if u.email == normalized), None)

    def fake_get_by_id(db, user_id: int) -> Optional[User]:
        return next((u for u in store.users if u.id == user_id), None)

    monkeypatch.setattr(auth_service, "get_user_by_email", fake_get_by_email)
    monkeypatch.setattr(auth_service, "get_user_by_id", fake_get_by_id)
    # Also patch dependencies module reference imported from auth_service
    from app.api import dependencies

    monkeypatch.setattr(dependencies, "get_user_by_id", fake_get_by_id)

    app.dependency_overrides[get_db] = lambda: store
    app.dependency_overrides[get_settings] = lambda: test_settings

    try:
        client = TestClient(app)

        # 1. Student registration succeeds
        res = client.post(
            "/api/auth/register",
            json={
                "full_name": "Priya Patel",
                "email": "Priya@Example.com",
                "password": "Password123!",
                "role": "student",
            },
        )
        assert res.status_code == 201
        assert res.json()["email"] == "priya@example.com"
        assert res.json()["role"] == "student"
        assert "hashed_password" not in res.json()

        # 2. Duplicate registration returns 409 Conflict
        dup = client.post(
            "/api/auth/register",
            json={
                "full_name": "Priya Patel",
                "email": "priya@example.com",
                "password": "Password123!",
                "role": "student",
            },
        )
        assert dup.status_code == 409

        # 3. Staff registration without valid invite code returns 403
        bad_staff = client.post(
            "/api/auth/register",
            json={
                "full_name": "Dr. Mehta",
                "email": "mehta@example.com",
                "password": "Password123!",
                "role": "staff",
                "staff_invite_code": "WRONG-CODE",
            },
        )
        assert bad_staff.status_code == 403

        # 4. Staff registration with valid invite code succeeds
        good_staff = client.post(
            "/api/auth/register",
            json={
                "full_name": "Dr. Mehta",
                "email": "mehta@example.com",
                "password": "Password123!",
                "role": "staff",
                "staff_invite_code": "TEST-STAFF-CODE",
            },
        )
        assert good_staff.status_code == 201
        assert good_staff.json()["role"] == "staff"

        # 5. Student login succeeds and can access /me, but is blocked from /staff-verify
        student_login = client.post(
            "/api/auth/login",
            json={"email": "priya@example.com", "password": "Password123!"},
        )
        assert student_login.status_code == 200
        student_token = student_login.json()["access_token"]

        me_res = client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert me_res.status_code == 200
        assert me_res.json()["email"] == "priya@example.com"

        forbidden_res = client.get(
            "/api/auth/staff-verify",
            headers={"Authorization": f"Bearer {student_token}"},
        )
        assert forbidden_res.status_code == 403

        # 6. Staff login succeeds and can access /staff-verify
        staff_login = client.post(
            "/api/auth/login",
            json={"email": "mehta@example.com", "password": "Password123!"},
        )
        assert staff_login.status_code == 200
        staff_token = staff_login.json()["access_token"]

        staff_res = client.get(
            "/api/auth/staff-verify",
            headers={"Authorization": f"Bearer {staff_token}"},
        )
        assert staff_res.status_code == 200
        assert staff_res.json()["role"] == "staff"

        # 7. Unauthenticated request to /me returns 401
        unauth = client.get("/api/auth/me")
        assert unauth.status_code == 401
    finally:
        app.dependency_overrides.clear()
