"""Unit tests for SQLAlchemy 2.0 ORM schema metadata and DB configuration."""

import app.models  # noqa: F401 - ensures all ORM models register on Base.metadata
from app.config import Settings
from app.database import Base


EXPECTED_TABLES = {
    "users",
    "documents",
    "conversations",
    "messages",
    "quiz_sessions",
    "quiz_questions",
    "quiz_answers",
    "flashcards",
    "flashcard_progress",
    "study_progress",
    "review_queue",
    "review_decisions",
    "workflow_checkpoints",
}


def test_all_expected_tables_registered() -> None:
    """All 12 normalized MySQL tables must exist in Base.metadata."""
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES


def test_mysql_dialect_url_escapes_special_characters() -> None:
    """MySQL connection URL should safely encode special characters in credentials."""
    settings = Settings(
        mysql_user="admin",
        mysql_password="p@ss/word%123",
        mysql_host="127.0.0.1",
        mysql_port=3306,
        mysql_database="ai_knowledge_assistant",
    )
    assert settings.sqlalchemy_database_url == (
        "mysql+pymysql://admin:p%40ss%2Fword%25123"
        "@127.0.0.1:3306/ai_knowledge_assistant?charset=utf8mb4"
    )


def test_foreign_key_relationships_present() -> None:
    """Verify key foreign-key links across normalized tables."""
    tables = Base.metadata.tables
    assert any(
        fk.column.table.name == "users" for fk in tables["documents"].foreign_keys
    )
    assert any(
        fk.column.table.name == "conversations" for fk in tables["messages"].foreign_keys
    )
    assert any(
        fk.column.table.name == "quiz_sessions"
        for fk in tables["quiz_questions"].foreign_keys
    )
    assert any(
        fk.column.table.name == "review_queue"
        for fk in tables["review_decisions"].foreign_keys
    )
