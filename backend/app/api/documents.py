"""Document upload, management, and extracted text preview routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.config import Settings, get_settings
from app.database import get_db
from app.models.user import User
from app.schemas.document import (
    DocumentChunkSchema,
    DocumentChunksResponse,
    DocumentDeleteResponse,
    DocumentExtractedResponse,
    DocumentResponse,
    ExtractedSegmentSchema,
    VectorSearchMatch,
    VectorSearchRequest,
    VectorSearchResponse,
)
from app.services.document_service import (
    delete_document_record,
    get_accessible_document,
    get_document_extracted_content,
    list_accessible_documents,
    list_document_chunks,
    reupload_document_file,
    search_accessible_documents,
    upload_and_extract_document,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a study document and extract its text",
)
async def upload_document(
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    subject: Optional[str] = Form(default=None),
    is_shared: bool = Form(default=False),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Upload PDF, DOCX, TXT, Markdown, or CSV study materials."""
    document = await upload_and_extract_document(
        db=db,
        settings=settings,
        current_user=current_user,
        file=file,
        title=title,
        subject=subject,
        is_shared=is_shared,
    )
    return DocumentResponse.model_validate(document)


@router.get(
    "",
    response_model=List[DocumentResponse],
    summary="List documents accessible to the authenticated user",
)
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[DocumentResponse]:
    """Return user's own documents and shared course materials (all for staff)."""
    docs = list_accessible_documents(db=db, current_user=current_user)
    return [DocumentResponse.model_validate(doc) for doc in docs]


@router.get(
    "/{document_id}",
    response_model=DocumentResponse,
    summary="Get metadata for a single accessible document",
)
def get_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Retrieve metadata for a document by ID."""
    doc = get_accessible_document(db=db, document_id=document_id, current_user=current_user)
    return DocumentResponse.model_validate(doc)


@router.get(
    "/{document_id}/extracted",
    response_model=DocumentExtractedResponse,
    summary="Inspect extracted text segments and page metadata",
)
def get_extracted_text(
    document_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> DocumentExtractedResponse:
    """Return extracted text pages/sections for verification and preview."""
    doc, segments = get_document_extracted_content(
        db=db,
        settings=settings,
        document_id=document_id,
        current_user=current_user,
    )
    return DocumentExtractedResponse(
        document_uid=doc.document_uid,
        title=doc.title,
        file_type=doc.file_type,
        page_count=doc.page_count,
        segments=[ExtractedSegmentSchema(**seg) for seg in segments],
    )


@router.get(
    "/{document_id}/chunks",
    response_model=DocumentChunksResponse,
    summary="Inspect token-aware chunks indexed in ChromaDB",
)
def get_chunks_for_document(
    document_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> DocumentChunksResponse:
    """Return ChromaDB chunks and metadata for an accessible document."""
    doc, chunks = list_document_chunks(
        db=db,
        settings=settings,
        document_id=document_id,
        current_user=current_user,
    )
    return DocumentChunksResponse(
        document_id=doc.id,
        document_uid=doc.document_uid,
        title=doc.title,
        chunk_count=len(chunks),
        chunks=[DocumentChunkSchema(**chunk) for chunk in chunks],
    )


@router.post(
    "/search",
    response_model=VectorSearchResponse,
    summary="Run semantic vector search across accessible documents",
)
def search_documents(
    payload: VectorSearchRequest,
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> VectorSearchResponse:
    """Embed the query and retrieve top-k matching chunks from ChromaDB."""
    matches = search_accessible_documents(
        settings=settings,
        current_user=current_user,
        query=payload.query,
        top_k=payload.top_k,
        document_ids=payload.document_ids,
        subject=payload.subject,
    )
    return VectorSearchResponse(
        query=payload.query,
        total_matches=len(matches),
        matches=[VectorSearchMatch(**item) for item in matches],
    )


@router.put(
    "/{document_id}/reupload",
    response_model=DocumentResponse,
    summary="Re-upload an updated file for an existing document",
)
async def reupload_document(
    document_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Replace an existing document's file and re-run text extraction."""
    updated = await reupload_document_file(
        db=db,
        settings=settings,
        document_id=document_id,
        current_user=current_user,
        file=file,
    )
    return DocumentResponse.model_validate(updated)


@router.delete(
    "/{document_id}",
    response_model=DocumentDeleteResponse,
    summary="Delete a document and its stored files",
)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
) -> DocumentDeleteResponse:
    """Delete document metadata from MySQL and remove files from disk."""
    deleted = delete_document_record(
        db=db,
        settings=settings,
        document_id=document_id,
        current_user=current_user,
    )
    return DocumentDeleteResponse(
        message="Document deleted successfully.",
        document_id=deleted.id,
        document_uid=deleted.document_uid,
    )
