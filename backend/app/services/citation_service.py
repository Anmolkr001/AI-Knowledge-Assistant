"""Citation generation and strict anti-hallucination validation service."""

import re
from pathlib import Path
from typing import Any, List, Tuple

from app.schemas.chat import CitationSchema, CitationValidationSchema

SOURCE_TAG_PATTERN = re.compile(r"\[Source\s+(\d+)\]", re.IGNORECASE)
DOC_PAGE_TAG_PATTERN = re.compile(
    r"\[([^\[\]]+?)\s*[,—–-]\s*Page\s+(\d+)\]",
    re.IGNORECASE,
)


def _normalize_doc_name(name: str) -> str:
    """Normalize a document title or filename for safe comparison."""
    cleaned = name.strip().lower()
    stem = Path(cleaned).stem
    return re.sub(r"\s+", " ", stem or cleaned)


def _match_chunk_by_doc_and_page(
    doc_ref: str, page_number: int, chunks: List[dict[str, Any]]
) -> int | None:
    """Return 1-based source index if (doc_ref, page_number) exists in chunks."""
    norm_ref = _normalize_doc_name(doc_ref)
    for idx, chunk in enumerate(chunks, start=1):
        meta = chunk.get("metadata", {})
        chunk_page = int(meta.get("page_number", 0))
        if chunk_page != page_number:
            continue

        title_norm = _normalize_doc_name(str(meta.get("document_name", "")))
        filename_norm = _normalize_doc_name(str(meta.get("original_filename", "")))
        if norm_ref in {title_norm, filename_norm} or (
            norm_ref and (norm_ref in title_norm or title_norm in norm_ref)
        ):
            return idx
    return None


def _build_citation_from_chunk(source_index: int, chunk: dict[str, Any]) -> CitationSchema:
    """Create a CitationSchema strictly from retrieved ChromaDB metadata."""
    meta = chunk.get("metadata", {})
    doc_id = int(meta.get("document_id", 0))
    doc_name = str(meta.get("document_name", "Unknown Document"))
    page_number = int(meta.get("page_number", 1))
    display_name = str(meta.get("original_filename") or doc_name)

    return CitationSchema(
        citation_id=f"doc-{doc_id}-p-{page_number}",
        source_index=source_index,
        document_id=doc_id,
        document_name=display_name,
        page_number=page_number,
        citation_label=f"{display_name} — Page {page_number}",
        source_text=(chunk.get("text") or "").strip(),
        similarity_score=float(chunk.get("similarity_score", 0.0)),
        rerank_score=(
            float(chunk["rerank_score"])
            if chunk.get("rerank_score") is not None
            else None
        ),
    )


def validate_and_build_citations(
    answer_text: str, chunks: List[dict[str, Any]]
) -> Tuple[str, List[CitationSchema], CitationValidationSchema]:
    """Validate LLM citation references against retrieved chunks and sanitize fakes."""
    if not chunks:
        return (
            answer_text,
            [],
            CitationValidationSchema(
                all_citations_valid=True,
                cited_count=0,
                fallback_attached=False,
                invalid_references=[],
            ),
        )

    sanitized_answer = answer_text
    cited_indices: list[int] = []
    invalid_references: list[str] = []

    # 1. Validate [Source N] references
    for match in SOURCE_TAG_PATTERN.finditer(answer_text):
        full_tag = match.group(0)
        idx = int(match.group(1))
        if 1 <= idx <= len(chunks):
            if idx not in cited_indices:
                cited_indices.append(idx)
        else:
            invalid_references.append(full_tag)
            sanitized_answer = sanitized_answer.replace(full_tag, "").strip()

    # 2. Validate [Document Name, Page P] or [Document Name — Page P] references
    for match in DOC_PAGE_TAG_PATTERN.finditer(answer_text):
        full_tag = match.group(0)
        doc_ref = match.group(1)
        page_num = int(match.group(2))
        matched_idx = _match_chunk_by_doc_and_page(doc_ref, page_num, chunks)
        if matched_idx is not None:
            if matched_idx not in cited_indices:
                cited_indices.append(matched_idx)
        else:
            invalid_references.append(full_tag)
            sanitized_answer = sanitized_answer.replace(full_tag, "").strip()

    # Clean up extra spaces left behind if fabricated tags were stripped
    sanitized_answer = re.sub(r" {2,}", " ", sanitized_answer)

    fallback_attached = False
    if cited_indices:
        selected_indices = cited_indices
    else:
        # Attach top retrieved chunks (up to 3) when LLM omits explicit inline tags
        selected_indices = list(range(1, min(len(chunks), 3) + 1))
        fallback_attached = True

    citations: List[CitationSchema] = []
    seen_doc_pages: set[tuple[int, int]] = set()
    for idx in selected_indices:
        chunk = chunks[idx - 1]
        citation = _build_citation_from_chunk(idx, chunk)
        key = (citation.document_id, citation.page_number)
        if key not in seen_doc_pages:
            seen_doc_pages.add(key)
            citations.append(citation)

    validation = CitationValidationSchema(
        all_citations_valid=(len(invalid_references) == 0),
        cited_count=len(citations),
        fallback_attached=fallback_attached,
        invalid_references=invalid_references,
    )
    return sanitized_answer, citations, validation
