"""Token-aware text chunking that preserves document and page metadata."""

from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, List

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import Settings
from app.models.document import Document
from app.services.ingestion_service import ExtractedSegment


@dataclass
class DocumentChunk:
    """Represents a single token-bounded chunk ready for embedding and indexing."""

    chunk_id: str
    text: str
    metadata: dict[str, Any]
    token_count: int


@lru_cache
def _get_encoding() -> tiktoken.Encoding:
    """Cache the cl100k_base tokenizer encoding."""
    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    """Count exact tokens in text using the cl100k_base BPE tokenizer."""
    if not text:
        return 0
    return len(_get_encoding().encode(text))


def chunk_document_segments(
    document: Document,
    segments: List[ExtractedSegment],
    settings: Settings,
) -> List[DocumentChunk]:
    """Split extracted page/section segments into token-aware chunks with metadata."""
    chunk_size = settings.chunk_size_tokens
    chunk_overlap = min(settings.chunk_overlap_tokens, max(0, chunk_size // 2))

    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base",
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    created_iso = (
        document.created_at.isoformat()
        if document.created_at
        else datetime.now(timezone.utc).isoformat()
    )

    chunks: List[DocumentChunk] = []
    chunk_index = 0

    for segment in segments:
        segment_text = segment.text.strip()
        if not segment_text:
            continue

        split_texts = splitter.split_text(segment_text)
        for piece in split_texts:
            cleaned = piece.strip()
            if not cleaned:
                continue

            token_len = count_tokens(cleaned)
            chunk_id = f"{document.document_uid}::chunk_{chunk_index}"

            # ChromaDB metadata only supports str, int, float, or bool values.
            metadata: dict[str, Any] = {
                "document_id": int(document.id),
                "document_uid": str(document.document_uid),
                "document_name": str(document.title),
                "original_filename": str(document.original_filename),
                "page_number": int(segment.page_number),
                "chunk_index": int(chunk_index),
                "subject": str(document.subject or "General"),
                "uploaded_by": int(document.uploaded_by),
                "is_shared": bool(document.is_shared),
                "token_count": int(token_len),
                "created_at": created_iso,
            }

            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    text=cleaned,
                    metadata=metadata,
                    token_count=token_len,
                )
            )
            chunk_index += 1

    return chunks
