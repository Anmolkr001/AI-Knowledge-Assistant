"""Follow-up question detection and standalone query rewriting service."""

import logging
import re
from typing import List

from app.config import Settings
from app.models.conversation import Message
from app.services.llm_service import generate_chat_completion

logger = logging.getLogger(__name__)

FOLLOW_UP_PRONOUN_PATTERN = re.compile(
    r"\b(it|its|they|them|their|theirs|this|that|these|those|he|she|his|her|him|former|latter)\b",
    re.IGNORECASE,
)

FOLLOW_UP_PREFIXES = (
    "and ",
    "what about",
    "how about",
    "why ",
    "why?",
    "explain more",
    "tell me more",
    "elaborate",
    "give an example",
    "give me an example",
    "can you expand",
    "compare them",
    "what are its",
    "what are their",
)

REWRITE_SYSTEM_PROMPT = """You rewrite conversational follow-up questions into standalone academic search queries.

Rules:
1. Given the brief recent conversation and the latest student follow-up question, rewrite ONLY the latest question so it is completely self-contained without needing prior messages.
2. Preserve all technical terms, document subjects, and intent.
3. Do NOT answer the question. Return ONLY the rewritten standalone question in one concise sentence."""


def is_follow_up_question(question: str, recent_messages: List[Message]) -> bool:
    """Determine whether a question depends on prior conversation turns."""
    if not recent_messages:
        return False

    cleaned = question.strip()
    lowered = cleaned.lower()

    if any(lowered.startswith(prefix) for prefix in FOLLOW_UP_PREFIXES):
        return True

    if FOLLOW_UP_PRONOUN_PATTERN.search(cleaned):
        return True

    # Very short elliptical queries following prior turns (e.g., "Any disadvantages?")
    word_count = len(cleaned.split())
    if word_count <= 5:
        return True

    return False


def format_recent_history(
    recent_messages: List[Message], max_messages: int = 6, max_chars_per_msg: int = 450
) -> str:
    """Format a bounded sliding window of recent messages without bloating context."""
    window = recent_messages[-max_messages:]
    lines: list[str] = []
    for msg in window:
        role_label = "Student" if msg.role.value == "user" else "Assistant"
        snippet = " ".join(msg.content.strip().split())
        if len(snippet) > max_chars_per_msg:
            snippet = snippet[: max_chars_per_msg - 3].rstrip() + "..."
        lines.append(f"{role_label}: {snippet}")
    return "\n".join(lines)


def rewrite_follow_up_question(
    settings: Settings,
    question: str,
    recent_messages: List[Message],
) -> tuple[str, bool]:
    """Rewrite a follow-up question into a standalone query when necessary."""
    cleaned = question.strip()
    if not is_follow_up_question(cleaned, recent_messages):
        return cleaned, False

    history_text = format_recent_history(recent_messages, max_messages=6)
    prompt = (
        f"Recent Conversation:\n{history_text}\n\n"
        f"Latest Follow-up Question: {cleaned}\n\n"
        "Standalone Question:"
    )

    try:
        rewritten = generate_chat_completion(
            settings=settings,
            system_prompt=REWRITE_SYSTEM_PROMPT,
            user_prompt=prompt,
            temperature=0.0,
        )
        standalone = " ".join(rewritten.strip().strip('"').split())
        if standalone and len(standalone) >= 4:
            return standalone, True
    except Exception as exc:
        logger.warning("Follow-up query rewrite failed, falling back to original: %s", exc)

    return cleaned, False
