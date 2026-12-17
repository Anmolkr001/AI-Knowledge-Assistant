"""Tests for health and root endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    """Root endpoint should return API welcome metadata."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert data["docs"] == "/docs"
    assert data["health"] == "/api/health"


def test_health_endpoint() -> None:
    """Health endpoint should report healthy status and non-sensitive config."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["app_name"] == "AI Knowledge Assistant"
    assert "llm_provider" in data
    assert "timestamp" in data


def test_cors_allows_frontend_origin() -> None:
    """CORS headers should allow requests from the Vite dev server origin."""
    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_database_operational_error_returns_503_with_cors() -> None:
    """Database connection failures should return 503 JSON with CORS headers."""
    from sqlalchemy.exc import OperationalError

    from app.database import get_db

    def failing_db():
        raise OperationalError("SELECT 1", {}, Exception("Connection refused"))

    app.dependency_overrides[get_db] = failing_db
    try:
        response = client.post(
            "/api/auth/login",
            headers={"Origin": "http://localhost:5173"},
            json={"email": "student@example.com", "password": "Password@123"},
        )
        assert response.status_code == 503
        assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
        assert response.json()["error"] == "Database unavailable"
    finally:
        app.dependency_overrides.clear()
