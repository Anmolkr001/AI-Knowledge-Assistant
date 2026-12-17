"""Pydantic schemas for Study Guide Generation and Placement Interview Practice."""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.chat import CitationSchema


class StudyGuideRequest(BaseModel):
    """Request payload to generate a structured study guide from uploaded materials."""

    document_id: Optional[int] = None
    topic: Optional[str] = Field(default=None, max_length=200)
    subject: Optional[str] = Field(default=None, max_length=120)
    max_chunks: int = Field(default=8, ge=2, le=15)


class ConceptItem(BaseModel):
    """Important concept extracted from study documents."""

    name: str
    explanation: str


class DefinitionItem(BaseModel):
    """Key term and grounded definition."""

    term: str
    definition: str


class StudyGuideResponse(BaseModel):
    """Structured exam-ready study guide backed by retrieved document citations."""

    title: str
    topic: str
    chapter_summaries: List[str] = Field(default_factory=list)
    important_concepts: List[ConceptItem] = Field(default_factory=list)
    key_definitions: List[DefinitionItem] = Field(default_factory=list)
    important_formulas: List[str] = Field(default_factory=list)
    revision_notes: List[str] = Field(default_factory=list)
    exam_preparation_points: List[str] = Field(default_factory=list)
    citations: List[CitationSchema] = Field(default_factory=list)
    model_used: str


class InterviewPracticeRequest(BaseModel):
    """Request payload to generate placement interview questions from study notes."""

    document_id: Optional[int] = None
    topic: Optional[str] = Field(default=None, max_length=200)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_count: int = Field(default=5, ge=2, le=12)


class InterviewQuestionItem(BaseModel):
    """Technical or conceptual placement question with follow-ups and model answer."""

    category: Literal["technical", "conceptual"]
    question: str
    model_answer: str
    follow_up_questions: List[str] = Field(default_factory=list)
    source_reference: str


class InterviewPracticeResponse(BaseModel):
    """Placement interview practice set grounded in uploaded technical materials."""

    topic: str
    difficulty: str
    questions: List[InterviewQuestionItem] = Field(default_factory=list)
    citations: List[CitationSchema] = Field(default_factory=list)
    model_used: str
