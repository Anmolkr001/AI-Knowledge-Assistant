"""Authentication and role-verification API routes."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_staff
from app.config import Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.auth_service import (
    authenticate_user,
    create_access_token,
    register_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a student or verified staff account",
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    """Create a new user account with bcrypt password hashing."""
    return register_user(db=db, payload=payload, settings=settings)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and obtain a JWT access token",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Validate credentials and issue a signed Bearer JWT token."""
    user = authenticate_user(db=db, email=payload.email, password=payload.password)
    token, expires_in = create_access_token(user=user, settings=settings)
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get currently authenticated user profile",
)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    """Return the profile of the user identified by the Bearer token."""
    return current_user


@router.get(
    "/staff-verify",
    summary="Verify faculty/staff role-based access control",
)
def verify_staff_access(staff_user: User = Depends(require_staff)) -> dict[str, str]:
    """Confirm the authenticated user holds the staff role."""
    return {
        "status": "authorized",
        "role": staff_user.role.value,
        "email": staff_user.email,
    }
