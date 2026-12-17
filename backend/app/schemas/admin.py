"""Pydantic schemas for Admin Dashboard overview, user/doc management, and reviews."""

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.document import DocumentStatus
from app.models.review import ReviewStatus
from app.models.user import UserRole


class AdminOverviewResponse(BaseModel):
    """System-wide performance and usage overview for staff/faculty."""

    total_users: int
    total_students: int
    total_staff: int
    total_documents: int
    completed_documents: int
    failed_documents: int
    vector_chunks_indexed: int
    total_conversations: int
    total_messages: int
    grounded_answers: int
    ungrounded_answers: int
    grounded_rate_percentage: float
    total_quizzes_completed: int
    average_quiz_score: float
    pending_reviews: int
    total_workflow_runs: int
    total_workflow_retries: int


class AdminUserItem(BaseModel):
    """User record visible in Admin User Management."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime


class AdminUserUpdateRequest(BaseModel):
    """Staff update payload to change user role or active status."""

    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class AdminDocumentItem(BaseModel):
    """Document metadata item visible in Admin Document Management."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_uid: str
    title: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    subject: Optional[str] = None
    page_count: int
    chunk_count: int
    status: DocumentStatus
    is_shared: bool
    uploaded_by: int
    created_at: datetime


class AdminDocumentUpdateRequest(BaseModel):
    """Staff update payload to toggle shared visibility of a document."""

    is_shared: bool


class FlagMessageRequest(BaseModel):
    """Student/staff feedback payload flagging an AI response for faculty review."""

    message_id: int
    reason: str = Field(..., min_length=3, max_length=255)


class ReviewDecisionRequest(BaseModel):
    """Faculty decision payload for a queued AI response."""

    decision: Literal["approved", "corrected", "rejected"]
    corrected_answer: Optional[str] = Field(default=None, max_length=10000)
    notes: Optional[str] = Field(default=None, max_length=2000)


class ReviewDecisionResponse(BaseModel):
    """Audit record of a faculty decision."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    review_queue_id: int
    reviewer_id: int
    decision: ReviewStatus
    corrected_answer: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class ReviewQueueItemResponse(BaseModel):
    """Queued AI response with student context and prior review decisions."""

    id: int
    message_id: Optional[int] = None
    user_id: int
    student_email: Optional[str] = None
    question_text: str
    ai_answer: str
    failure_reason: str
    status: ReviewStatus
    created_at: datetime
    updated_at: datetime
    decisions: List[ReviewDecisionResponse] = Field(default_factory=list)
