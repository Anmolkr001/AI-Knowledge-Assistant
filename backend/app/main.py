"""FastAPI application entry point with CORS, logging, and error handling."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.conversations import router as conversations_router
from app.api.documents import router as documents_router
from app.api.flashcards import router as flashcards_router
from app.api.health import router as health_router
from app.api.progress import router as progress_router
from app.api.quizzes import router as quizzes_router
from app.api.reviews import router as reviews_router
from app.api.study import router as study_router
from app.config import get_settings
from app.logging_config import setup_logging
from app.schemas.health import ErrorResponse

settings = get_settings()
setup_logging(debug=settings.debug)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and shutdown lifecycle events."""
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title=settings.app_name,
    description="RAG-Based Study and Knowledge Assistant API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Format HTTPException errors consistently without leaking internals."""
    logger.warning("HTTP %s on %s: %s", exc.status_code, request.url.path, exc.detail)
    payload = ErrorResponse(
        error="Request failed",
        detail=exc.detail,
        status_code=exc.status_code,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=payload.model_dump(),
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return clean 422 validation error responses."""
    logger.warning("Validation error on %s: %s", request.url.path, exc.errors())
    payload = ErrorResponse(
        error="Validation error",
        detail=exc.errors(),
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=payload.model_dump(),
    )


def _cors_headers_for_request(request: Request) -> dict[str, str]:
    """Attach CORS headers on error responses that bypass CORSMiddleware."""
    origin = request.headers.get("origin")
    if origin and ("*" in settings.cors_origin_list or origin in settings.cors_origin_list):
        return {
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Vary": "Origin",
        }
    return {}


@app.exception_handler(OperationalError)
async def database_exception_handler(request: Request, exc: OperationalError) -> JSONResponse:
    """Return 503 with CORS headers when MySQL is unreachable or misconfigured."""
    logger.error("Database connection error on %s: %s", request.url.path, exc)
    payload = ErrorResponse(
        error="Database unavailable",
        detail=(
            "Cannot connect to the MySQL database. Ensure the MySQL91 service is running "
            "and backend/.env credentials match your local MySQL server."
        ),
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=payload.model_dump(),
        headers=_cors_headers_for_request(request),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch unexpected errors and hide raw stack traces from clients."""
    logger.exception("Unhandled error on %s", request.url.path)
    payload = ErrorResponse(
        error="Internal server error",
        detail="An unexpected error occurred. Please try again later.",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=payload.model_dump(),
        headers=_cors_headers_for_request(request),
    )


app.include_router(health_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(conversations_router, prefix="/api")
app.include_router(quizzes_router, prefix="/api")
app.include_router(flashcards_router, prefix="/api")
app.include_router(progress_router, prefix="/api")
app.include_router(study_router, prefix="/api")
app.include_router(admin_router, prefix="/api")
app.include_router(reviews_router, prefix="/api")


@app.get("/", tags=["Root"])
def read_root() -> dict[str, str]:
    """Provide basic API entry metadata and documentation pointer."""
    return {
        "message": f"Welcome to {settings.app_name} API",
        "docs": "/docs",
        "health": "/api/health",
    }
