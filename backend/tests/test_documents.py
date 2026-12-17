"""Unit and API tests for document upload validation, extraction, and RBAC."""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from docx import Document as DocxDocument
from fastapi.testclient import TestClient

from app.api import documents as documents_router
from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.main import app
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.services import document_service, ingestion_service


class InMemoryDocumentDB:
    """Minimal in-memory DB session to test document lifecycle without MySQL."""

    def __init__(self) -> None:
        self.docs: list[Document] = []
        self._next_id = 1
        self._pending: Document | None = None

    def add(self, doc: Document) -> None:
        self._pending = doc

    def commit(self) -> None:
        now = datetime.now(timezone.utc)
        if self._pending is not None:
            doc = self._pending
            doc.id = self._next_id
            doc.created_at = now
            doc.updated_at = now
            self._next_id += 1
            self.docs.append(doc)
            self._pending = None
        else:
            for doc in self.docs:
                doc.updated_at = now

    def refresh(self, doc: Document) -> None:
        return None

    def delete(self, doc: Document) -> None:
        self.docs = [d for d in self.docs if d.id != doc.id]


def make_user(user_id: int, role: UserRole) -> User:
    return User(
        id=user_id,
        full_name=f"User {user_id}",
        email=f"user{user_id}@example.com",
        hashed_password="x",
        role=role,
        is_active=True,
    )


def test_extract_markdown_csv_and_docx(tmp_path: Path) -> None:
    """Extractors should preserve structure, headings, and CSV columns/rows."""
    md_file = tmp_path / "notes.md"
    md_file.write_text("# Topic A\nAlpha content\n# Topic B\nBeta content", encoding="utf-8")
    md_segments = ingestion_service.extract_document_segments(md_file, "md")
    assert len(md_segments) == 2
    assert md_segments[0].metadata["section_heading"] == "Topic A"

    csv_file = tmp_path / "grades.csv"
    csv_file.write_text("Topic,Hours\nOS,4\nDBMS,6", encoding="utf-8")
    csv_segments = ingestion_service.extract_document_segments(csv_file, "csv")
    assert len(csv_segments) == 1
    assert "Topic: OS | Hours: 4" in csv_segments[0].text

    docx_file = tmp_path / "lecture.docx"
    doc = DocxDocument()
    doc.add_heading("Deadlocks", level=1)
    doc.add_paragraph("Coffman conditions define deadlock.")
    doc.save(str(docx_file))
    docx_segments = ingestion_service.extract_document_segments(docx_file, "docx")
    assert len(docx_segments) == 1
    assert "Coffman conditions" in docx_segments[0].text


def test_extract_pdf_preserves_page_numbers(tmp_path: Path, monkeypatch) -> None:
    """PDF extractor must attach 1-based page numbers from PdfReader."""
    fake_pdf = tmp_path / "slides.pdf"
    fake_pdf.write_bytes(b"%PDF-1.4\n%%EOF")

    class FakePage:
        def __init__(self, content: str) -> None:
            self._content = content

        def extract_text(self) -> str:
            return self._content

    class FakeReader:
        def __init__(self, path: str) -> None:
            self.pages = [FakePage("Page one OS"), FakePage("Page two Scheduling")]

    monkeypatch.setattr(ingestion_service, "PdfReader", FakeReader)
    segments = ingestion_service.extract_document_segments(fake_pdf, "pdf")
    assert [s.page_number for s in segments] == [1, 2]
    assert segments[1].text == "Page two Scheduling"


def test_upload_validation_extraction_reupload_and_delete(
    tmp_path: Path, monkeypatch
) -> None:
    """Verify secure upload, path sanitization, RBAC, re-upload, and delete."""
    store = InMemoryDocumentDB()
    student = make_user(1, UserRole.STUDENT)
    staff = make_user(2, UserRole.STAFF)
    active_user = {"current": student}

    test_settings = Settings(
        upload_dir=str(tmp_path / "uploads"),
        chroma_persist_dir=str(tmp_path / "chroma_db"),
        chroma_collection_name="test_documents_collection",
        max_upload_size_mb=1,
    )

    def fake_embed_texts(texts, model_name: str):
        return [[1.0, 0.0, 0.0, 0.0] for _ in texts]

    def fake_embed_query(query: str, model_name: str):
        return [1.0, 0.0, 0.0, 0.0]

    monkeypatch.setattr(document_service, "embed_texts", fake_embed_texts)
    monkeypatch.setattr(document_service, "embed_query", fake_embed_query)

    def fake_list(db, current_user: User):
        if current_user.role == UserRole.STAFF:
            return list(store.docs)
        return [
            d
            for d in store.docs
            if d.uploaded_by == current_user.id or d.is_shared
        ]

    def fake_get(db, document_id: int, current_user: User):
        doc = next((d for d in store.docs if d.id == document_id), None)
        if doc is None:
            from fastapi import HTTPException

            raise HTTPException(status_code=404, detail="Document not found.")
        if (
            current_user.role != UserRole.STAFF
            and doc.uploaded_by != current_user.id
            and not doc.is_shared
        ):
            from fastapi import HTTPException

            raise HTTPException(status_code=403, detail="Forbidden")
        return doc

    monkeypatch.setattr(document_service, "list_accessible_documents", fake_list)
    monkeypatch.setattr(document_service, "get_accessible_document", fake_get)
    monkeypatch.setattr(documents_router, "list_accessible_documents", fake_list)
    monkeypatch.setattr(documents_router, "get_accessible_document", fake_get)

    app.dependency_overrides[get_db] = lambda: store
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_current_user] = lambda: active_user["current"]

    try:
        client = TestClient(app)

        # 1. Reject disallowed extension
        bad_ext = client.post(
            "/api/documents/upload",
            files={"file": ("malware.exe", b"MZ123", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        # 2. Reject fake PDF magic bytes
        fake_pdf = client.post(
            "/api/documents/upload",
            files={"file": ("notes.pdf", b"NOT_A_PDF", "application/pdf")},
        )
        assert fake_pdf.status_code == 400

        # 3. Student cannot publish shared document
        shared_attempt = client.post(
            "/api/documents/upload",
            data={"is_shared": "true"},
            files={"file": ("notes.txt", b"Process scheduling basics", "text/plain")},
        )
        assert shared_attempt.status_code == 403

        # 4. Path traversal filename is safely sanitized and extracted
        upload_res = client.post(
            "/api/documents/upload",
            data={"title": "OS Notes", "subject": "Operating Systems"},
            files={
                "file": (
                    "../../etc/os_notes.txt",
                    b"CPU scheduling allocates processor time.",
                    "text/plain",
                )
            },
        )
        assert upload_res.status_code == 201
        doc_data = upload_res.json()
        assert doc_data["status"] == DocumentStatus.COMPLETED.value
        assert doc_data["original_filename"] == "os_notes.txt"
        assert doc_data["page_count"] == 1
        assert doc_data["chunk_count"] >= 1

        # 5. Inspect extracted segments and ChromaDB chunks
        extracted_res = client.get(f"/api/documents/{doc_data['id']}/extracted")
        assert extracted_res.status_code == 200
        assert "CPU scheduling" in extracted_res.json()["segments"][0]["text"]

        chunks_res = client.get(f"/api/documents/{doc_data['id']}/chunks")
        assert chunks_res.status_code == 200
        assert chunks_res.json()["chunk_count"] >= 1

        search_res = client.post(
            "/api/documents/search",
            json={"query": "CPU scheduling", "top_k": 3},
        )
        assert search_res.status_code == 200
        assert search_res.json()["total_matches"] >= 1

        # 6. Re-upload updated Markdown file
        buf = BytesIO(b"# Scheduling\nRound robin time quantum\n# Memory\nPaging")
        reupload_res = client.put(
            f"/api/documents/{doc_data['id']}/reupload",
            files={"file": ("os_v2.md", buf.getvalue(), "text/markdown")},
        )
        assert reupload_res.status_code == 200
        assert reupload_res.json()["file_type"] == "md"
        assert reupload_res.json()["page_count"] == 2

        # 7. Staff uploads a shared document; student can see it but cannot delete it
        active_user["current"] = staff
        staff_doc = client.post(
            "/api/documents/upload",
            data={"title": "DBMS Syllabus", "is_shared": "true"},
            files={"file": ("syllabus.txt", b"Normalization 1NF 2NF 3NF", "text/plain")},
        )
        assert staff_doc.status_code == 201
        staff_doc_id = staff_doc.json()["id"]

        active_user["current"] = student
        list_res = client.get("/api/documents")
        assert len(list_res.json()) == 2

        delete_shared = client.delete(f"/api/documents/{staff_doc_id}")
        assert delete_shared.status_code == 403

        # 8. Student deletes own document and files are removed from disk
        delete_own = client.delete(f"/api/documents/{doc_data['id']}")
        assert delete_own.status_code == 200
        assert not (tmp_path / "uploads" / f"{doc_data['document_uid']}.md").exists()
    finally:
        app.dependency_overrides.clear()
