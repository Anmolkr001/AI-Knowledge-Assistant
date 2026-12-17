"""Unit and integration tests for token-aware chunking and ChromaDB vector store."""

from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.models.document import Document, DocumentStatus
from app.services.chunking_service import chunk_document_segments, count_tokens
from app.services.ingestion_service import ExtractedSegment
from app.services import vector_store_service


def make_doc(
    doc_id: int,
    uid: str,
    title: str,
    uploaded_by: int,
    is_shared: bool = False,
    subject: str = "Operating Systems",
) -> Document:
    now = datetime.now(timezone.utc)
    return Document(
        id=doc_id,
        document_uid=uid,
        title=title,
        original_filename=f"{title}.pdf",
        stored_filename=f"{uid}.pdf",
        file_path=f"/tmp/{uid}.pdf",
        file_type="pdf",
        mime_type="application/pdf",
        file_size_bytes=1024,
        subject=subject,
        page_count=2,
        chunk_count=0,
        status=DocumentStatus.COMPLETED,
        is_shared=is_shared,
        uploaded_by=uploaded_by,
        created_at=now,
        updated_at=now,
    )


def test_token_aware_chunking_preserves_metadata(tmp_path: Path) -> None:
    """Chunking should respect token limits and keep page_number metadata."""
    settings = Settings(
        chunk_size_tokens=100,
        chunk_overlap_tokens=20,
        chroma_persist_dir=str(tmp_path / "chroma"),
    )
    doc = make_doc(1, "uid-1", "OS Notes", uploaded_by=7)
    long_page = " ".join(["CPU scheduling allocates processor cycles."] * 35)
    segments = [
        ExtractedSegment(page_number=12, text=long_page, metadata={}),
        ExtractedSegment(page_number=15, text="Deadlock requires four Coffman conditions.", metadata={}),
    ]

    chunks = chunk_document_segments(doc, segments, settings)
    assert len(chunks) >= 3
    assert all(c.token_count <= 105 for c in chunks)
    assert chunks[0].metadata["page_number"] == 12
    assert chunks[-1].metadata["page_number"] == 15
    assert chunks[-1].metadata["document_name"] == "OS Notes"
    assert chunks[-1].metadata["uploaded_by"] == 7
    assert count_tokens("Hello world") >= 2


def test_chromadb_crud_dedup_and_role_filtering(tmp_path: Path) -> None:
    """ChromaDB service must deduplicate, filter by ownership/shared, and clean up."""
    settings = Settings(
        chroma_persist_dir=str(tmp_path / "chroma"),
        chroma_collection_name="test_vector_store",
        chunk_size_tokens=200,
        chunk_overlap_tokens=40,
    )

    doc_student_1 = make_doc(10, "uid-s1", "Student 1 Notes", uploaded_by=1, is_shared=False, subject="OS")
    doc_student_2 = make_doc(20, "uid-s2", "Student 2 Secret", uploaded_by=2, is_shared=False, subject="DBMS")
    doc_shared = make_doc(30, "uid-shared", "Course Syllabus", uploaded_by=99, is_shared=True, subject="OS")

    c1 = chunk_document_segments(
        doc_student_1,
        [ExtractedSegment(page_number=1, text="Round robin scheduling uses time quantum.", metadata={})],
        settings,
    )
    c2 = chunk_document_segments(
        doc_student_2,
        [ExtractedSegment(page_number=1, text="B+ trees speed up database indexing.", metadata={})],
        settings,
    )
    c3 = chunk_document_segments(
        doc_shared,
        [ExtractedSegment(page_number=3, text="Midterm covers process scheduling and memory.", metadata={})],
        settings,
    )

    # Orthogonal unit vectors so cosine similarity cleanly distinguishes topics
    vector_store_service.add_document_chunks(settings, c1, [[1.0, 0.0, 0.0]])
    # Repeated ingestion of same document must NOT duplicate vectors
    vector_store_service.add_document_chunks(settings, c1, [[1.0, 0.0, 0.0]])
    vector_store_service.add_document_chunks(settings, c2, [[0.0, 1.0, 0.0]])
    vector_store_service.add_document_chunks(settings, c3, [[0.9, 0.1, 0.0]])

    health = vector_store_service.check_vector_store_health(settings)
    assert health["status"] == "healthy"
    assert health["total_chunks"] == 3

    # Student 1 should see only own doc (10) + shared doc (30), NEVER Student 2's doc (20)
    student1_matches = vector_store_service.search_with_filters(
        settings=settings,
        query_embedding=[0.0, 1.0, 0.0],
        user_id=1,
        is_staff=False,
        top_k=10,
    )
    returned_doc_ids = {m["metadata"]["document_id"] for m in student1_matches}
    assert 20 not in returned_doc_ids
    assert returned_doc_ids == {10, 30}

    # Staff can search across all documents including subject filter
    staff_matches = vector_store_service.search_with_filters(
        settings=settings,
        query_embedding=[0.0, 1.0, 0.0],
        user_id=99,
        is_staff=True,
        top_k=5,
        subject="DBMS",
    )
    assert len(staff_matches) == 1
    assert staff_matches[0]["metadata"]["document_id"] == 20

    # Updating and deleting removes old chunks cleanly
    updated_c1 = chunk_document_segments(
        doc_student_1,
        [ExtractedSegment(page_number=2, text="Priority scheduling uses aging.", metadata={})],
        settings,
    )
    vector_store_service.update_document_chunks(settings, "uid-s1", updated_c1, [[1.0, 0.0, 0.0]])
    stored_c1 = vector_store_service.get_document_chunks(settings, "uid-s1")
    assert len(stored_c1) == 1
    assert stored_c1[0]["metadata"]["page_number"] == 2

    vector_store_service.delete_document_chunks(settings, "uid-s1")
    assert vector_store_service.get_document_chunks(settings, "uid-s1") == []
