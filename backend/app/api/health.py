"""Health check API routes."""

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings, get_settings
from app.database import check_database_connection
from app.schemas.health import (
    DatabaseHealthResponse,
    HealthResponse,
    VectorStoreHealthResponse,
)
from app.services.vector_store_service import check_vector_store_health

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=HealthResponse,
    summary="Check backend service health",
)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service status and non-sensitive runtime configuration."""
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        environment=settings.app_env,
        version="0.3.0",
        llm_provider=settings.llm_provider,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/db",
    response_model=DatabaseHealthResponse,
    summary="Check MySQL database connectivity",
)
def database_health_check(
    settings: Settings = Depends(get_settings),
) -> DatabaseHealthResponse:
    """Execute a lightweight SELECT 1 against MySQL to verify connectivity."""
    try:
        check_database_connection()
    except SQLAlchemyError as exc:
        logger.error("MySQL health check failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MySQL database is unreachable. Verify credentials and server status.",
        ) from exc

    return DatabaseHealthResponse(
        status="connected",
        database=settings.mysql_database,
        host=settings.mysql_host,
        port=settings.mysql_port,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/vector-store",
    response_model=VectorStoreHealthResponse,
    summary="Check ChromaDB vector store health and indexed chunk count",
)
def vector_store_health_check(
    settings: Settings = Depends(get_settings),
) -> VectorStoreHealthResponse:
    """Verify persistent ChromaDB connectivity and collection status."""
    try:
        info = check_vector_store_health(settings)
    except Exception as exc:
        logger.error("ChromaDB health check failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ChromaDB vector store is unavailable.",
        ) from exc

    return VectorStoreHealthResponse(
        status=info["status"],
        collection_name=info["collection_name"],
        total_chunks=info["total_chunks"],
        embedding_model=info["embedding_model"],
        persist_directory=info["persist_directory"],
        timestamp=datetime.now(timezone.utc),
    )
