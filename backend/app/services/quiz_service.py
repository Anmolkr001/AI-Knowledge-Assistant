"""Quiz generation and deterministic programmatic grading service."""

import re
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import Settings
from app.models.quiz import (
    DifficultyLevel,
    QuestionType,
    QuizAnswer,
    QuizQuestion,
    QuizSession,
)
from app.models.user import User
from app.schemas.quiz import (
    QuizAnswerInput,
    QuizGenerateRequest,
    QuizGradedItem,
    QuizResultResponse,
)
from app.services.llm_service import generate_chat_completion
from app.services.progress_service import record_progress_event
from app.services.study_service import (
    _build_context_xml,
    _extract_json_object,
    _gather_study_chunks,
)

QUIZ_SYSTEM_PROMPT = """You are an academic exam-question author creating grounded quiz questions from uploaded study materials.

Rules:
1. Create questions strictly from the provided <source> blocks inside <context>.
2. Never invent facts not present in <context>.
3. For "mcq", provide 4 clear options and set "correct_answer" to the EXACT string of the winning option.
4. For "true_false", set "options" to ["True", "False"] and "correct_answer" to either "True" or "False".
5. For "short_answer", set "options" to null and "correct_answer" to a concise 1-2 sentence model answer containing key terms.
6. Include "source_label" matching a source in <context> (e.g., "OS Notes.pdf — Page 12").
7. Return ONLY valid JSON matching:
{
  "questions": [
    {
      "question_text": "string",
      "options": ["opt1", "opt2", "opt3", "opt4"] or null,
      "correct_answer": "string",
      "explanation": "string",
      "source_label": "string"
    }
  ]
}"""

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "for", "and", "or", "that", "this", "it", "with", "as", "by",
    "from", "at", "which", "who", "when", "where", "how", "what",
}


def _normalize_text(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (value or "").strip().lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def _content_tokens(value: str) -> set[str]:
    return {
        tok for tok in _normalize_text(value).split() if tok and tok not in STOPWORDS
    }


def _normalize_boolean_label(value: str) -> str:
    norm = _normalize_text(value)
    if norm in {"true", "t", "yes", "1"}:
        return "true"
    if norm in {"false", "f", "no", "0"}:
        return "false"
    return norm


def grade_single_answer(
    question: QuizQuestion, submitted_answer: str
) -> tuple[bool, float, str]:
    """Grade a student's quiz answer deterministically in Python (never via LLM)."""
    submitted = (submitted_answer or "").strip()
    correct = (question.correct_answer or "").strip()

    if not submitted:
        return False, 0.0, "No answer submitted."

    if question.question_type == QuestionType.TRUE_FALSE:
        is_match = _normalize_boolean_label(submitted) == _normalize_boolean_label(correct)
        return (
            is_match,
            1.0 if is_match else 0.0,
            "Correct!" if is_match else f"Incorrect. Expected '{correct}'.",
        )

    if question.question_type == QuestionType.MCQ:
        norm_sub = _normalize_text(submitted)
        norm_cor = _normalize_text(correct)
        is_match = norm_sub == norm_cor

        # Also support single-letter choice ("A", "B", "C", "D") mapped to options
        if not is_match and question.options and len(norm_sub) == 1 and norm_sub in "abcd":
            opt_idx = ord(norm_sub) - ord("a")
            if 0 <= opt_idx < len(question.options):
                is_match = _normalize_text(question.options[opt_idx]) == norm_cor

        return (
            is_match,
            1.0 if is_match else 0.0,
            "Correct!" if is_match else f"Incorrect. Correct answer: {correct}",
        )

    # SHORT_ANSWER: deterministic token coverage + sequence similarity
    norm_sub = _normalize_text(submitted)
    norm_cor = _normalize_text(correct)
    if norm_sub == norm_cor:
        return True, 1.0, "Exact match!"

    sub_tokens = _content_tokens(submitted)
    cor_tokens = _content_tokens(correct)
    token_recall = len(sub_tokens & cor_tokens) / max(1, len(cor_tokens))
    seq_ratio = SequenceMatcher(None, norm_sub, norm_cor).ratio()
    combined = max(token_recall, (0.65 * token_recall + 0.35 * seq_ratio))

    if combined >= 0.70:
        return True, 1.0, "Correct! Key concepts covered."
    if combined >= 0.40:
        return False, 0.5, "Partially correct — key details were missing."
    return False, 0.0, "Incorrect. Review the model answer and source reference."


def generate_quiz_session(
    db: Session,
    settings: Settings,
    current_user: User,
    payload: QuizGenerateRequest,
) -> QuizSession:
    """Generate quiz questions from study chunks and persist them in MySQL."""
    chunks, resolved_topic = _gather_study_chunks(
        db=db,
        settings=settings,
        current_user=current_user,
        document_id=payload.document_id,
        topic=payload.topic,
        subject=None,
        max_chunks=8,
    )

    context_xml = _build_context_xml(chunks)
    prompt = (
        f"{context_xml}\n\n"
        f"Topic: {resolved_topic}\n"
        f"Difficulty: {payload.difficulty.value}\n"
        f"Question Type: {payload.question_type.value}\n"
        f"Count: {payload.num_questions}\n\n"
        f"Generate exactly {payload.num_questions} '{payload.question_type.value}' questions."
    )
    raw = generate_chat_completion(
        settings=settings,
        system_prompt=QUIZ_SYSTEM_PROMPT,
        user_prompt=prompt,
        temperature=0.3,
    )
    data = _extract_json_object(raw)
    items = [
        item for item in (data.get("questions") or [])
        if isinstance(item, dict) and item.get("question_text") and item.get("correct_answer")
    ]
    if not items:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to generate valid quiz questions from the retrieved content.",
        )

    session = QuizSession(
        user_id=current_user.id,
        document_id=payload.document_id,
        topic=resolved_topic[:200],
        difficulty=payload.difficulty,
        question_type=payload.question_type,
        total_questions=len(items),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    created_questions: List[QuizQuestion] = []
    for idx, item in enumerate(items):
        options: Optional[List[str]] = None
        if payload.question_type == QuestionType.TRUE_FALSE:
            options = ["True", "False"]
        elif payload.question_type == QuestionType.MCQ:
            raw_opts = item.get("options") or []
            options = [str(o).strip() for o in raw_opts if str(o).strip()]

        q = QuizQuestion(
            quiz_session_id=session.id,
            question_text=str(item["question_text"]).strip(),
            question_type=payload.question_type,
            options=options,
            correct_answer=str(item["correct_answer"]).strip(),
            explanation=str(item.get("explanation") or "").strip() or None,
            source_reference={"label": str(item.get("source_label") or resolved_topic).strip()},
            order_index=idx,
        )
        db.add(q)
        created_questions.append(q)

    db.commit()
    for q in created_questions:
        db.refresh(q)
    session.questions = created_questions
    return session


def list_user_quiz_sessions(db: Session, current_user: User) -> List[QuizSession]:
    """List quiz attempts created by the authenticated user."""
    stmt = (
        select(QuizSession)
        .where(QuizSession.user_id == current_user.id)
        .order_by(QuizSession.created_at.desc(), QuizSession.id.desc())
    )
    return list(db.execute(stmt).scalars().all())


def get_user_quiz_session(
    db: Session, session_id: int, current_user: User
) -> QuizSession:
    """Retrieve a quiz session with questions after verifying ownership."""
    stmt = (
        select(QuizSession)
        .options(selectinload(QuizSession.questions))
        .where(QuizSession.id == session_id)
    )
    session = db.execute(stmt).scalar_one_or_none()
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Quiz session not found.",
        )
    if session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this quiz session.",
        )
    return session


def submit_quiz_answers(
    db: Session,
    session_id: int,
    current_user: User,
    answers: List[QuizAnswerInput],
) -> QuizResultResponse:
    """Programmatically grade submitted answers, store results, and compute final score."""
    session = get_user_quiz_session(db, session_id, current_user)
    if session.completed_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This quiz session has already been submitted and graded.",
        )

    answer_map = {item.question_id: item.submitted_answer for item in answers}
    graded_items: List[QuizGradedItem] = []
    total_points = 0.0
    correct_count = 0

    for question in session.questions:
        submitted = answer_map.get(question.id, "")
        is_correct, score_awarded, feedback = grade_single_answer(question, submitted)
        if is_correct:
            correct_count += 1
        total_points += score_awarded

        db.add(
            QuizAnswer(
                quiz_question_id=question.id,
                user_id=current_user.id,
                submitted_answer=submitted,
                is_correct=is_correct,
                score_awarded=score_awarded,
                feedback=feedback,
            )
        )
        graded_items.append(
            QuizGradedItem(
                question_id=question.id,
                question_text=question.question_text,
                submitted_answer=submitted,
                correct_answer=question.correct_answer,
                is_correct=is_correct,
                score_awarded=score_awarded,
                feedback=feedback,
                explanation=question.explanation,
                source_reference=question.source_reference,
            )
        )

    total_q = max(1, len(session.questions))
    score_pct = round((total_points / total_q) * 100.0, 2)
    completed_at = datetime.now(timezone.utc)
    session.score = score_pct
    session.completed_at = completed_at
    db.commit()

    record_progress_event(
        db=db,
        user_id=current_user.id,
        topic=session.topic,
        document_id=session.document_id,
        increment_sessions=1,
        quiz_score=score_pct,
    )

    return QuizResultResponse(
        session_id=session.id,
        topic=session.topic,
        difficulty=session.difficulty,
        question_type=session.question_type,
        total_questions=len(session.questions),
        correct_count=correct_count,
        score_percentage=score_pct,
        completed_at=completed_at,
        results=graded_items,
    )
