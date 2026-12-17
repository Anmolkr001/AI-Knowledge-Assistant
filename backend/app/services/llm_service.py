"""Configurable hosted LLM provider abstraction (no local LLM / Ollama)."""

import logging
from typing import Any

from fastapi import HTTPException, status
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import Settings

logger = logging.getLogger(__name__)

PLACEHOLDER_KEYS = {"", "your_hosted_llm_api_key_here", "changeme"}


def _validate_api_key(api_key: str) -> str:
    """Ensure a hosted LLM API key is configured before making external calls."""
    cleaned = (api_key or "").strip()
    if cleaned.lower() in PLACEHOLDER_KEYS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Hosted LLM API key is not configured. "
                "Set LLM_API_KEY in backend/.env and restart the backend."
            ),
        )
    return cleaned


def _extract_text_content(content: Any) -> str:
    """Normalize LangChain AIMessage content across string or block-list formats."""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content).strip()


def get_chat_model(
    settings: Settings, temperature: float = 0.2
) -> BaseChatModel:
    """Instantiate a hosted LangChain chat model from environment settings."""
    provider = settings.llm_provider.strip().lower()
    api_key = _validate_api_key(settings.llm_api_key)

    if provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=settings.llm_model,
            google_api_key=api_key,
            temperature=temperature,
            max_retries=2,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=(
            f"Unsupported LLM_PROVIDER '{settings.llm_provider}'. "
            "Currently supported hosted provider: gemini."
        ),
    )


def generate_chat_completion(
    settings: Settings,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
) -> str:
    """Invoke the configured hosted LLM API safely without exposing secrets."""
    model = get_chat_model(settings=settings, temperature=temperature)
    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    try:
        response = model.invoke(messages)
        text = _extract_text_content(response.content)
        if not text:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="The hosted LLM returned an empty response.",
            )
        return text
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Hosted LLM invocation failed (%s): %s", settings.llm_provider, exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to generate response from the hosted LLM provider.",
        ) from exc
