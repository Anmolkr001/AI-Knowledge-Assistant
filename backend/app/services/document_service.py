"""Document validation, secure storage, and lifecycle management service."""

import logging
import uuid
import zipfile
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.document import Document, DocumentStatus
from app.models.user import User, UserRole
from app.services.chunking_service import chunk_document_segments
from app.services.embedding_service import embed_query, embed_texts
from app.services.ingestion_service import (
    ExtractedSegment,
    extract_document_segments,
    load_extracted_segments,
    save_extracted_segments,
)
from app.services.vector_store_service import (
    add_document_chunks,
    delete_document_chunks,
    get_document_chunks,
    search_with_filters,
)

logger = logging.getLogger(__name__)

EXTENSION_TO_CANONICAL = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".csv": "csv",
}

ALLOWED_MIMES_BY_TYPE: dict[str, set[str]] = {
    "pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
        "application/zip",
    },
    "txt": {"text/plain", "application/octet-stream"},
    "md": {"text/markdown", "text/x-markdown", "text/plain", "application/octet-stream"},
    "csv": {
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
        "text/plain",
        "application/octet-stream",
    },
}

DEFAULT_MIME_BY_TYPE: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain",
    "md": "text/markdown",
    "csv": "text/csv",
}


def _sanitize_filename(filename: Optional[str]) -> str:
    """Strip directory components to prevent path traversal attacks."""
    raw_name = (filename or "").strip()
    safe_name = Path(raw_name).name
    if not safe_name or safe_name in (".", ".."):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid filename is required.",
        )
    return safe_name


def _validate_extension_and_mime(
    safe_filename: str, content_type: Optional[str]
) -> tuple[str, str]:
    """Validate file extension and declared MIME type against allowlists."""
    ext = Path(safe_filename).suffix.lower()
    canonical_type = EXTENSION_TO_CANONICAL.get(ext)
    if canonical_type is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Allowed formats: PDF, DOCX, TXT, MD, CSV.",
        )

    declared_mime = (content_type or "").split(";")[0].strip().lower()
    allowed_mimes = ALLOWED_MIMES_BY_TYPE[canonical_type]
    if declared_mime and declared_mime not in allowed_mimes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid MIME type '{declared_mime}' for .{canonical_type} upload.",
        )

    normalized_mime = (
        declared_mime
        if declared_mime and declared_mime != "application/octet-stream"
        else DEFAULT_MIME_BY_TYPE[canonical_type]
    )
    return canonical_type, normalized_mime


def _verify_file_signature(file_path: Path, file_type: str) -> None:
    """Verify binary signatures or text validity to block disguised payloads."""
    with file_path.open("rb") as handle:
        header = handle.read(4096)

    if not header:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if file_type == "pdf":
        if not header.lstrip().startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid PDF header.",
            )
    elif file_type == "docx":
        if not zipfile.is_zipfile(file_path):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match a valid DOCX archive.",
            )
        with zipfile.ZipFile(file_path, "r") as archive:
            if "word/document.xml" not in archive.namelist():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Uploaded archive is not a valid DOCX document.",
                )
    elif file_type in ("txt", "md", "csv"):
        if b"\x00" in header:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Binary data is not allowed inside text, Markdown, or CSV files.",
            )


async def _write_validated_upload(
    upload: UploadFile, target_path: Path, max_size_bytes: int
) -> int:
    """Stream upload to disk while enforcing maximum file size."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    total_bytes = 0
    chunk_size = 1024 * 64

    try:
        with target_path.open("wb") as out_file:
            while True:
                chunk = await upload.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_size_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=(
                            f"File exceeds maximum allowed size of "
                            f"{max_size_bytes // (1024 * 1024)} MB."
                        ),
                    )
                out_file.write(chunk)
    except Exception:
        if target_path.exists():
            target_path.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    if total_bytes == 0:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    return total_bytes


def _safe_upload_target(upload_dir: Path, filename: str) -> Path:
    """Resolve a path inside upload_dir and enforce path-containment check."""
    upload_root = upload_dir.resolve()
    target = (upload_root / filename).resolve()
    if not target.is_relative_to(upload_root):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid storage path.",
        )
    return target


def _extracted_json_path(upload_dir: Path, document_uid: str) -> Path:
    """Return path to extracted page/section JSON sidecar for a document."""
    return _safe_upload_target(upload_dir, f"{document_uid}.extracted.json")


def _cleanup_document_files(upload_dir: Path, document: Document) -> None:
    """Remove stored binary file and extracted JSON sidecar from disk."""
    stored_path = Path(document.file_path)
    if stored_path.exists():
        stored_path.unlink(missing_ok=True)
    extracted_path = _extracted_json_path(upload_dir, document.document_uid)
    if extracted_path.exists():
        extracted_path.unlink(missing_ok=True)


async def upload_and_extract_document(
    db: Session,
    settings: Settings,
    current_user: User,
    file: UploadFile,
    title: Optional[str],
    subject: Optional[str],
    is_shared: bool,
) -> Document:
    """Validate an uploaded document, persist metadata in MySQL, and extract text."""
    if is_shared and current_user.role != UserRole.STAFF:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only faculty/staff users can publish shared course documents.",
        )

    safe_name = _sanitize_filename(file.filename)
    file_type, mime_type = _validate_extension_and_mime(safe_name, file.content_type)
    document_uid = str(uuid.uuid4())
    stored_filename = f"{document_uid}.{file_type}"
    target_path = _safe_upload_target(settings.upload_path, stored_filename)
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    file_size_bytes = await _write_validated_upload(file, target_path, max_bytes)
    try:
        _verify_file_signature(target_path, file_type)
    except Exception:
        target_path.unlink(missing_ok=True)
        raise

    resolved_title = (title or "").strip() or Path(safe_name).stem
    resolved_subject = (subject or "").strip() or None

    document = Document(
        document_uid=document_uid,
        title=resolved_title[:255],
        original_filename=safe_name[:255],
        stored_filename=stored_filename,
        file_path=str(target_path),
        file_type=file_type,
        mime_type=mime_type,
        file_size_bytes=file_size_bytes,
        subject=resolved_subject[:120] if resolved_subject else None,
        page_count=0,
        chunk_count=0,
        status=DocumentStatus.PROCESSING,
        is_shared=is_shared,
        uploaded_by=current_user.id,
    )
    db.add(document)
    db.commit()
    db.refresh(document)

    _run_ingestion_pipeline(db, settings, document, target_path)
    return document


def _run_ingestion_pipeline(
    db: Session, settings: Settings, document: Document, file_path: Path
) -> List[ExtractedSegment]:
    """Extract text, chunk with token awareness, embed, and index into ChromaDB."""
    try:
        segments = extract_document_segments(file_path, document.file_type)
        extracted_path = _extracted_json_path(settings.upload_path, document.document_uid)
        save_extracted_segments(extracted_path, segments)

        chunks = chunk_document_segments(document, segments, settings)
        if not chunks:
            raise ValueError("No indexable text chunks could be created from this file.")

        embeddings = embed_texts(
            [chunk.text for chunk in chunks],
            model_name=settings.embedding_model,
        )
        indexed_count = add_document_chunks(settings, chunks, embeddings)

        document.page_count = len(segments)
        document.chunk_count = indexed_count
        document.status = DocumentStatus.COMPLETED
        document.error_message = None
        db.commit()
        db.refresh(document)
        return segments
    except Exception as exc:
        logger.warning(
            "Ingestion failed for document %s: %s", document.document_uid, exc
        )
        try:
            delete_document_chunks(settings, document.document_uid)
        except Exception:
            logger.exception(
                "Failed to roll back ChromaDB chunks for %s", document.document_uid
            )
        document.status = DocumentStatus.FAILED
        document.error_message = str(exc)[:1000]
        document.page_count = 0
        document.chunk_count = 0
        db.commit()
        db.refresh(document)
        return []


def list_accessible_documents(db: Session, current_user: User) -> List[Document]:
    """Return documents owned by the user or shared course documents (all for staff)."""
    stmt = select(Document).order_by(Document.created_at.desc(), Document.id.desc())
    if current_user.role != UserRole.STAFF:
        stmt = stmt.where(
            or_(
                Document.uploaded_by == current_user.id,
                Document.is_shared.is_(True),
            )
        )
    return list(db.execute(stmt).scalars().all())


def get_accessible_document(
    db: Session, document_id: int, current_user: User
) -> Document:
    """Fetch a document if the user owns it, it is shared, or user is staff."""
    stmt = select(Document).where(Document.id == document_id)
    document = db.execute(stmt).scalar_one_or_none()
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    if (
        current_user.role != UserRole.STAFF
        and document.uploaded_by != current_user.id
        and not document.is_shared
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this document.",
        )
    return document


def _ensure_manage_permission(document: Document, current_user: User) -> None:
    """Verify the user is allowed to modify or delete this document."""
    if current_user.role != UserRole.STAFF and document.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only modify or delete your own documents.",
        )


def get_document_extracted_content(
    db: Session, settings: Settings, document_id: int, current_user: User
) -> tuple[Document, List[dict]]:
    """Return document metadata and extracted segments for preview or chunking."""
    document = get_accessible_document(db, document_id, current_user)
    extracted_path = _extracted_json_path(settings.upload_path, document.document_uid)
    segments = load_extracted_segments(extracted_path)
    return document, segments


async def reupload_document_file(
    db: Session,
    settings: Settings,
    document_id: int,
    current_user: User,
    file: UploadFile,
) -> Document:
    """Replace an existing document's file on disk and re-extract text."""
    document = get_accessible_document(db, document_id, current_user)
    _ensure_manage_permission(document, current_user)

    safe_name = _sanitize_filename(file.filename)
    file_type, mime_type = _validate_extension_and_mime(safe_name, file.content_type)
    new_stored_filename = f"{document.document_uid}.{file_type}"
    new_target_path = _safe_upload_target(settings.upload_path, new_stored_filename)
    temp_target_path = _safe_upload_target(
        settings.upload_path, f"{document.document_uid}.tmp.{file_type}"
    )
    max_bytes = settings.max_upload_size_mb * 1024 * 1024

    file_size_bytes = await _write_validated_upload(file, temp_target_path, max_bytes)
    try:
        _verify_file_signature(temp_target_path, file_type)
    except Exception:
        temp_target_path.unlink(missing_ok=True)
        raise

    # Remove old vectors and files only after the replacement passes validation
    delete_document_chunks(settings, document.document_uid)
    _cleanup_document_files(settings.upload_path, document)
    temp_target_path.replace(new_target_path)

    document.original_filename = safe_name[:255]
    document.stored_filename = new_stored_filename
    document.file_path = str(new_target_path)
    document.file_type = file_type
    document.mime_type = mime_type
    document.file_size_bytes = file_size_bytes
    document.chunk_count = 0
    document.status = DocumentStatus.PROCESSING
    document.error_message = None
    db.commit()
    db.refresh(document)

    _run_ingestion_pipeline(db, settings, document, new_target_path)
    return document


def delete_document_record(
    db: Session, settings: Settings, document_id: int, current_user: User
) -> Document:
    """Delete vectors from ChromaDB, files from disk, and metadata from MySQL."""
    document = get_accessible_document(db, document_id, current_user)
    _ensure_manage_permission(document, current_user)

    delete_document_chunks(settings, document.document_uid)
    _cleanup_document_files(settings.upload_path, document)
    db.delete(document)
    db.commit()
    return document


def list_document_chunks(
    db: Session, settings: Settings, document_id: int, current_user: User
) -> tuple[Document, List[dict]]:
    """Retrieve stored ChromaDB chunks for an accessible document."""
    document = get_accessible_document(db, document_id, current_user)
    chunks = get_document_chunks(settings, document.document_uid)
    return document, chunks


def search_accessible_documents(
    settings: Settings,
    current_user: User,
    query: str,
    top_k: int = 5,
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
) -> List[dict]:
    """Embed a query and retrieve matching chunks from ChromaDB."""
    query_vector = embed_query(query, model_name=settings.embedding_model)
    return search_with_filters(
        settings=settings,
        query_embedding=query_vector,
        user_id=current_user.id,
        is_staff=(current_user.role == UserRole.STAFF),
        top_k=top_k,
        document_ids=document_ids,
        subject=subject,
    )
