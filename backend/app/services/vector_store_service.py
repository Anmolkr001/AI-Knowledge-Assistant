"""Persistent ChromaDB vector-store service for document indexing and retrieval."""

import logging
from functools import lru_cache
from typing import Any, List, Optional

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings as ChromaSettings

from app.config import Settings
from app.services.chunking_service import DocumentChunk

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def _get_chroma_client(persist_dir: str) -> chromadb.ClientAPI:
    """Return a cached PersistentClient pointing to the ChromaDB directory."""
    return chromadb.PersistentClient(
        path=persist_dir,
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _get_collection(settings: Settings) -> Collection:
    """Get or create the cosine-similarity ChromaDB collection."""
    persist_path = settings.chroma_path
    persist_path.mkdir(parents=True, exist_ok=True)
    client = _get_chroma_client(str(persist_path))
    return client.get_or_create_collection(
        name=settings.chroma_collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def delete_document_chunks(settings: Settings, document_uid: str) -> None:
    """Remove all stored chunks belonging to document_uid from ChromaDB."""
    collection = _get_collection(settings)
    collection.delete(where={"document_uid": str(document_uid)})


def add_document_chunks(
    settings: Settings,
    chunks: List[DocumentChunk],
    embeddings: List[List[float]],
) -> int:
    """Index chunks and embeddings into ChromaDB without creating duplicates."""
    if not chunks:
        return 0
    if len(chunks) != len(embeddings):
        raise ValueError("Chunk count and embedding count must match.")

    document_uid = chunks[0].metadata["document_uid"]
    delete_document_chunks(settings, document_uid)

    collection = _get_collection(settings)
    batch_size = 100
    for start in range(0, len(chunks), batch_size):
        batch_chunks = chunks[start : start + batch_size]
        batch_embeddings = embeddings[start : start + batch_size]
        collection.upsert(
            ids=[chunk.chunk_id for chunk in batch_chunks],
            documents=[chunk.text for chunk in batch_chunks],
            embeddings=batch_embeddings,
            metadatas=[chunk.metadata for chunk in batch_chunks],
        )

    return len(chunks)


def update_document_chunks(
    settings: Settings,
    document_uid: str,
    chunks: List[DocumentChunk],
    embeddings: List[List[float]],
) -> int:
    """Replace all existing vectors for a document with updated chunks."""
    delete_document_chunks(settings, document_uid)
    return add_document_chunks(settings, chunks, embeddings)


def get_document_chunks(settings: Settings, document_uid: str) -> List[dict[str, Any]]:
    """Retrieve all stored chunks and metadata for a document sorted by chunk_index."""
    collection = _get_collection(settings)
    result = collection.get(
        where={"document_uid": str(document_uid)},
        include=["documents", "metadatas"],
    )

    ids = result.get("ids") or []
    documents = result.get("documents") or []
    metadatas = result.get("metadatas") or []

    items = [
        {
            "chunk_id": chunk_id,
            "text": text,
            "metadata": meta or {},
        }
        for chunk_id, text, meta in zip(ids, documents, metadatas)
    ]
    items.sort(key=lambda item: item["metadata"].get("chunk_index", 0))
    return items


def _build_where_filter(
    user_id: int,
    is_staff: bool,
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Build a valid ChromaDB where-clause enforcing authorization and filters."""
    conditions: List[dict[str, Any]] = []

    if not is_staff:
        conditions.append(
            {
                "$or": [
                    {"uploaded_by": int(user_id)},
                    {"is_shared": True},
                ]
            }
        )

    if document_ids:
        unique_ids = [int(doc_id) for doc_id in dict.fromkeys(document_ids)]
        if len(unique_ids) == 1:
            conditions.append({"document_id": unique_ids[0]})
        else:
            conditions.append({"document_id": {"$in": unique_ids}})

    if subject and subject.strip():
        conditions.append({"subject": subject.strip()})

    if not conditions:
        return None
    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def search(
    settings: Settings,
    query_embedding: List[float],
    top_k: int = 10,
    where: Optional[dict[str, Any]] = None,
) -> List[dict[str, Any]]:
    """Search ChromaDB using cosine similarity and optional metadata filter."""
    collection = _get_collection(settings)
    total_count = collection.count()
    if total_count == 0:
        return []

    n_results = min(max(1, top_k), total_count)
    query_kwargs: dict[str, Any] = {
        "query_embeddings": [query_embedding],
        "n_results": n_results,
        "include": ["documents", "metadatas", "distances"],
    }
    if where is not None:
        query_kwargs["where"] = where

    raw = collection.query(**query_kwargs)
    ids = (raw.get("ids") or [[]])[0]
    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    distances = (raw.get("distances") or [[]])[0]

    matches: List[dict[str, Any]] = []
    for chunk_id, text, meta, distance in zip(ids, docs, metas, distances):
        # For normalized vectors under cosine space, similarity = 1 - cosine_distance.
        similarity = max(0.0, min(1.0, 1.0 - float(distance)))
        matches.append(
            {
                "chunk_id": chunk_id,
                "text": text,
                "metadata": meta or {},
                "distance": round(float(distance), 6),
                "similarity_score": round(similarity, 4),
            }
        )
    return matches


def search_with_filters(
    settings: Settings,
    query_embedding: List[float],
    user_id: int,
    is_staff: bool,
    top_k: int = 10,
    document_ids: Optional[List[int]] = None,
    subject: Optional[str] = None,
) -> List[dict[str, Any]]:
    """Search accessible document chunks with role-aware metadata filtering."""
    where = _build_where_filter(
        user_id=user_id,
        is_staff=is_staff,
        document_ids=document_ids,
        subject=subject,
    )
    return search(
        settings=settings,
        query_embedding=query_embedding,
        top_k=top_k,
        where=where,
    )


def check_vector_store_health(settings: Settings) -> dict[str, Any]:
    """Verify ChromaDB persistence client health and collection statistics."""
    persist_path = settings.chroma_path
    persist_path.mkdir(parents=True, exist_ok=True)
    client = _get_chroma_client(str(persist_path))
    heartbeat = client.heartbeat()
    collection = _get_collection(settings)
    return {
        "status": "healthy",
        "collection_name": settings.chroma_collection_name,
        "total_chunks": collection.count(),
        "embedding_model": settings.embedding_model,
        "persist_directory": str(persist_path),
        "heartbeat_ns": heartbeat,
    }
