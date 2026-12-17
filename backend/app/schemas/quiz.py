"""Pydantic schemas for Quiz Generation, programmatic grading, and session history."""

from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.quiz import DifficultyLevel, QuestionType


class QuizGenerateRequest(BaseModel):
    """Parameters to generate an interactive quiz from study materials."""

    document_id: Optional[int] = None
    topic: Optional[str] = Field(default=None, max_length=200)
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    question_type: QuestionType = QuestionType.MCQ
    num_questions: int = Field(default=5, ge=2, le=15)


class QuizQuestionPublic(BaseModel):
    """Quiz question delivered to the student without revealing the answer key."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    question_text: str
    question_type: QuestionType
    options: Optional[List[str]] = None
    source_reference: Optional[dict[str, Any]] = None
    order_index: int


class QuizSessionResponse(BaseModel):
    """Generated quiz session containing public questions."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    topic: str
    difficulty: DifficultyLevel
    question_type: QuestionType
    total_questions: int
    score: Optional[float] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    questions: List[QuizQuestionPublic] = Field(default_factory=list)


class QuizSessionSummary(BaseModel):
    """Compact summary item for quiz attempt history."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    topic: str
    difficulty: DifficultyLevel
    question_type: QuestionType
    total_questions: int
    score: Optional[float] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


class QuizAnswerInput(BaseModel):
    """Single answer submitted by the student."""

    question_id: int
    submitted_answer: str = Field(..., max_length=2000)


class QuizSubmitRequest(BaseModel):
    """Batch submission of answers for a quiz session."""

    answers: List[QuizAnswerInput] = Field(..., min_length=1)


class QuizGradedItem(BaseModel):
    """Programmatically graded feedback for one quiz question."""

    question_id: int
    question_text: str
    submitted_answer: str
    correct_answer: str
    is_correct: bool
    score_awarded: float
    feedback: str
    explanation: Optional[str] = None
    source_reference: Optional[dict[str, Any]] = None


class QuizResultResponse(BaseModel):
    """Final graded quiz report computed deterministically by the backend."""

    session_id: int
    topic: str
    difficulty: DifficultyLevel
    question_type: QuestionType
    total_questions: int
    correct_count: int
    score_percentage: float
    completed_at: datetime
    results: List[QuizGradedItem]
