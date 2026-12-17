"""Unit tests for citation generation, validation, and hallucination stripping."""

from app.services.citation_service import validate_and_build_citations


def _sample_chunks() -> list[dict]:
    return [
        {
            "chunk_id": "uid-1::chunk_0",
            "text": "Process scheduling determines which ready process receives CPU time.",
            "similarity_score": 0.91,
            "metadata": {
                "document_id": 1,
                "document_name": "Operating Systems Notes",
                "original_filename": "Operating Systems Notes.pdf",
                "page_number": 12,
                "chunk_index": 0,
            },
        },
        {
            "chunk_id": "uid-1::chunk_1",
            "text": "Preemptive scheduling allows interrupting a running process.",
            "similarity_score": 0.85,
            "metadata": {
                "document_id": 1,
                "document_name": "Operating Systems Notes",
                "original_filename": "Operating Systems Notes.pdf",
                "page_number": 15,
                "chunk_index": 1,
            },
        },
    ]


def test_valid_source_tags_produce_verified_citations() -> None:
    """[Source N] tags should resolve to exact page-level CitationSchema objects."""
    chunks = _sample_chunks()
    answer = (
        "Process scheduling allocates CPU time [Source 1], "
        "and preemptive scheduling can interrupt a running task [Source 2]."
    )

    cleaned, citations, validation = validate_and_build_citations(answer, chunks)
    assert cleaned == answer
    assert validation.all_citations_valid is True
    assert validation.fallback_attached is False
    assert validation.invalid_references == []
    assert [c.citation_label for c in citations] == [
        "Operating Systems Notes.pdf — Page 12",
        "Operating Systems Notes.pdf — Page 15",
    ]


def test_fabricated_source_and_page_references_are_rejected_and_stripped() -> None:
    """Invented [Source 99] or unretrieved page citations must be flagged & removed."""
    chunks = _sample_chunks()
    answer = (
        "Scheduling controls CPU access [Source 1]. "
        "Unrelated claim [Source 99] and [Fake Book.pdf — Page 404]."
    )

    cleaned, citations, validation = validate_and_build_citations(answer, chunks)
    assert validation.all_citations_valid is False
    assert "[Source 99]" in validation.invalid_references
    assert "[Fake Book.pdf — Page 404]" in validation.invalid_references
    assert "[Source 99]" not in cleaned
    assert "[Fake Book.pdf — Page 404]" not in cleaned
    assert len(citations) == 1
    assert citations[0].page_number == 12


def test_fallback_citations_attached_when_llm_omits_tags() -> None:
    """When LLM omits inline tags, verified top retrieved sources are attached."""
    chunks = _sample_chunks()
    answer = "Process scheduling determines which process gets the CPU."

    _, citations, validation = validate_and_build_citations(answer, chunks)
    assert validation.all_citations_valid is True
    assert validation.fallback_attached is True
    assert len(citations) == 2
