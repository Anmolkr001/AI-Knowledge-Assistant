"""Pydantic schemas for user registration, login, and JWT responses."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


class RegisterRequest(BaseModel):
    """Payload to register a new student or faculty/staff account."""

    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    role: UserRole = Field(default=UserRole.STUDENT)
    staff_invite_code: Optional[str] = Field(default=None, max_length=128)

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank names."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must contain at least 2 non-space characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email addresses to lowercase for consistent lookup."""
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    """Payload to authenticate an existing user with email and password."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        """Normalize email addresses to lowercase."""
        return str(value).strip().lower()


class UserResponse(BaseModel):
    """Public user profile returned by authentication endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT access token and authenticated user summary."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse
