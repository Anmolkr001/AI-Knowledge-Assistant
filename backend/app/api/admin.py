"""Staff-only Admin Dashboard API routes for overview, users, and documents."""

import json
from pathlib import Path
from typing import Any, List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import require_staff
from app.config import BASE_DIR, Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.admin import (
    AdminDocumentItem,
    AdminDocumentUpdateRequest,
    AdminOverviewResponse,
    AdminUserItem,
    AdminUserUpdateRequest,
)
from app.services.admin_service import (
    get_admin_overview,
    list_all_documents_admin,
    list_all_users,
    update_document_sharing,
    update_user_account,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    summary="Get system-wide performance and AI grounding overview",
)
def read_admin_overview(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    _: User = Depends(require_staff),
) -> AdminOverviewResponse:
    """Return aggregated system metrics (staff only)."""
    return get_admin_overview(db=db, settings=settings)


@router.get(
    "/users",
    response_model=List[AdminUserItem],
    summary="List all registered users (staff only)",
)
def read_all_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> List[AdminUserItem]:
    """Return all user accounts without password hashes."""
    return [AdminUserItem.model_validate(u) for u in list_all_users(db)]


@router.patch(
    "/users/{user_id}",
    response_model=AdminUserItem,
    summary="Update a user's role or active status (staff only)",
)
def modify_user_account(
    user_id: int,
    payload: AdminUserUpdateRequest,
    db: Session = Depends(get_db),
    staff_user: User = Depends(require_staff),
) -> AdminUserItem:
    """Activate/deactivate or change role of a user account."""
    updated = update_user_account(
        db=db,
        target_user_id=user_id,
        current_staff=staff_user,
        payload=payload,
    )
    return AdminUserItem.model_validate(updated)


@router.get(
    "/documents",
    response_model=List[AdminDocumentItem],
    summary="List all uploaded documents across users (staff only)",
)
def read_all_documents(
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> List[AdminDocumentItem]:
    """Return all system documents for administrative management."""
    return [AdminDocumentItem.model_validate(d) for d in list_all_documents_admin(db)]


@router.patch(
    "/documents/{document_id}",
    response_model=AdminDocumentItem,
    summary="Toggle shared visibility of a document (staff only)",
)
def modify_document_sharing(
    document_id: int,
    payload: AdminDocumentUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_staff),
) -> AdminDocumentItem:
    """Share or unshare a document across students."""
    updated = update_document_sharing(
        db=db, document_id=document_id, is_shared=payload.is_shared
    )
    return AdminDocumentItem.model_validate(updated)


@router.get(
    "/evaluation",
    summary="Read latest executed RAG evaluation report (staff only)",
)
def read_evaluation_report(
    _: User = Depends(require_staff),
) -> dict[str, Any]:
    """Return measured evaluation report JSON if evaluation has been run."""
    report_path = Path(BASE_DIR) / "evaluation" / "EVALUATION_REPORT.json"
    if not report_path.exists():
        return {
            "status": "not_run",
            "message": "No evaluation report has been generated yet. Run 'python -m evaluation.run_evaluation' inside backend/.",
            "metrics": None,
            "cases": [],
        }
    return json.loads(report_path.read_text(encoding="utf-8"))
