"""Pydantic schemas for Student Dashboard analytics and topic learning progress."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class LogStudySessionRequest(BaseModel):
    """Payload to record a focused study session for a topic or document."""

    topic: str = Field(..., min_length=2, max_length=200)
    document_id: Optional[int] = None


class TopicProgressSchema(BaseModel):
    """Aggregated learning activity and mastery for a single study topic."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    topic: str
    document_id: Optional[int] = None
    study_sessions_count: int
    questions_asked_count: int
    quizzes_completed_count: int
    average_quiz_score: float
    last_studied_at: Optional[datetime] = None


class FlashcardMasterySchema(BaseModel):
    """Summary of student recall across generated flashcards."""

    total: int
    know_count: int
    review_again_count: int
    new_count: int
    mastery_percentage: float


class RecentConversationSchema(BaseModel):
    """Recent chat thread shown on the student dashboard."""

    id: int
    title: str
    message_count: int
    updated_at: datetime


class RecentQuizSchema(BaseModel):
    """Recent completed or active quiz attempt."""

    id: int
    topic: str
    difficulty: str
    question_type: str
    score: Optional[float] = None
    completed_at: Optional[datetime] = None


class StudentDashboardResponse(BaseModel):
    """Complete aggregated metrics for the Student Dashboard."""

    total_uploaded_documents: int
    total_accessible_documents: int
    total_questions_asked: int
    total_study_sessions: int
    quizzes_completed: int
    average_quiz_score: float
    flashcard_mastery: FlashcardMasterySchema
    topic_progress: List[TopicProgressSchema] = Field(default_factory=list)
    recent_conversations: List[RecentConversationSchema] = Field(default_factory=list)
    recent_quizzes: List[RecentQuizSchema] = Field(default_factory=list)
