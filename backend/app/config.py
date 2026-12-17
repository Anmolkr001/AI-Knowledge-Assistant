"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Centralized, type-validated configuration for the backend."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "AI Knowledge Assistant"
    app_env: str = "development"
    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8000

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # MySQL
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "ai_knowledge_assistant"

    # Auth & Security
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    staff_invite_code: str = "FACULTY-2026-INVITE"
    ai_rate_limit_per_minute: int = Field(default=30, ge=1, le=600)

    # Hosted LLM
    llm_provider: str = "gemini"
    llm_model: str = "gemini-2.5-flash"
    llm_api_key: str = ""

    # RAG & Vector Store
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    chroma_persist_dir: str = "./chroma_db"
    chroma_collection_name: str = "study_documents"
    rag_candidate_k: int = Field(default=10, ge=3, le=50)
    rag_top_k: int = Field(default=4, ge=1, le=20)
    rag_min_similarity_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    rag_min_rerank_score: float = Field(default=0.20, ge=0.0, le=1.0)
    rag_enable_reranking: bool = True

    # Ingestion
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = Field(default=20, ge=1, le=100)
    chunk_size_tokens: int = Field(default=500, ge=100, le=2000)
    chunk_overlap_tokens: int = Field(default=100, ge=0, le=500)

    @property
    def cors_origin_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        """Resolve upload directory path relative to backend root."""
        path = Path(self.upload_dir)
        return path if path.is_absolute() else (BASE_DIR / path).resolve()

    @property
    def chroma_path(self) -> Path:
        """Resolve ChromaDB persistence directory relative to backend root."""
        path = Path(self.chroma_persist_dir)
        return path if path.is_absolute() else (BASE_DIR / path).resolve()

    @property
    def sqlalchemy_database_url(self) -> str:
        """Build a URL-safe SQLAlchemy MySQL+PyMySQL connection string."""
        user = quote_plus(self.mysql_user)
        password = quote_plus(self.mysql_password)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so .env is parsed once."""
    return Settings()
