"""Pydantic schemas for health check and standardized error responses."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response model returned by GET /api/health."""

    status: str = Field(..., examples=["healthy"])
    app_name: str
    environment: str
    version: str
    llm_provider: str
    timestamp: datetime


class DatabaseHealthResponse(BaseModel):
    """Response model returned by GET /api/health/db."""

    status: str = Field(..., examples=["connected"])
    database: str
    host: str
    port: int
    timestamp: datetime


class VectorStoreHealthResponse(BaseModel):
    """Response model returned by GET /api/health/vector-store."""

    status: str = Field(..., examples=["healthy"])
    collection_name: str
    total_chunks: int
    embedding_model: str
    persist_directory: str
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Standardized error payload that never exposes raw stack traces."""

    error: str
    detail: Optional[Any] = None
    status_code: int
