"""FastAPI router exposing ingestion and retrieval endpoints."""

from __future__ import annotations

from typing import Any
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from chromadb import HttpClient

from app.dependencies import get_llm_client, get_pipeline, get_chroma_client, get_query_augmentation_client
from app.llm_client import LLMClient
from app.query_augmentation import QueryAugmentationClient
from ingestion.pipeline import Pipeline
from schemas import (
    DocumentList,
    DocumentRecord,
    DocumentStats,
    QueryRequest,
    QueryResponse,
    QueryResult,
    ChromaDBStats,
    ChromaCollectionInfo,
    DocumentContentResponse,
)

router = APIRouter(prefix="", tags=["retrieval"])


@router.get("/healthz")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/query", response_model=QueryResponse)
async def run_query(
    payload: QueryRequest,
    pipeline: Pipeline = Depends(get_pipeline),
    llm_client: LLMClient | None = Depends(get_llm_client),
    query_augmentation: QueryAugmentationClient | None = Depends(get_query_augmentation_client),
) -> QueryResponse:  # type: ignore[override]
    if not payload.query.strip():
        raise HTTPException(status_code=400, detail="Query text must not be empty")
    
    # Augment query using metadata if available
    augmented_query = payload.query
    print("Original query:", augmented_query)
    if query_augmentation:
        try:
            augmented_query = await query_augmentation.augment_query(payload.query)
            print("Augmented query:", augmented_query)
        except Exception as e:
            # Log error but continue with original query
            import logging
            logging.getLogger(__name__).warning("Query augmentation failed: %s", e)
    
    # Use augmented query for retrieval
    augmented_payload = QueryRequest(
        query=augmented_query,
        top_k=payload.top_k,
        score_threshold=payload.score_threshold,
        metadata_filters=payload.metadata_filters,
        use_mmr=payload.use_mmr,
        mmr_lambda=payload.mmr_lambda,
    )
    
    print("Augmented payload:", augmented_payload)

    results = await pipeline.query(augmented_payload)
    print(f"Retrieved {len(results)} results")
    # load corpus metadata and add as queryresponse to results
    meta_data_path =  Path('metadata/corpus_metadata.json')
    meta_data = meta_data_path.read_text(encoding='utf-8') if meta_data_path.exists() else "No metadata found."
    results.append(QueryResult(
        text="Corpus Metadata",
        score=1.0,
        metadata={"content": meta_data}
    ))

    answer = None
    if llm_client:
        # Use original query for answer generation (user-facing)
        answer = await llm_client.generate_answer(payload.query, results)
    elif not results:
        answer = LLMClient.DEFAULT_FALLBACK_RESPONSE
    answer_text = answer or ""
    return QueryResponse(
        results=[
            QueryResult(text=item.text, score=item.score, metadata=item.metadata)
            for item in results
        ],
        answer=answer_text,
    )


@router.post("/ingest/run", status_code=202)
async def trigger_full_ingest(pipeline: Pipeline = Depends(get_pipeline)) -> dict[str, str]:  # type: ignore[override]
    await pipeline.run_full()
    return {"status": "ingestion-complete"}


@router.post("/ingest/clear-and-reindex", status_code=202)
async def clear_and_reindex(pipeline: Pipeline = Depends(get_pipeline)) -> dict[str, Any]:  # type: ignore[override]
    """Clear all documents from ChromaDB and PostgreSQL, then re-index everything from source.
    
    This operation will:
    1. Delete all documents from ChromaDB collection
    2. Delete all documents from PostgreSQL
    3. Clear corpus metadata
    4. Re-run full ingestion pipeline
    
    Returns status information including counts of deleted and indexed documents.
    """
    try:
        result = await pipeline.clear_and_reindex()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/documents", response_model=DocumentList)
async def list_indexed_documents(pipeline: Pipeline = Depends(get_pipeline)) -> DocumentList:  # type: ignore[override]
    rows = await pipeline.list_documents()
    return DocumentList(
        documents=[
            DocumentRecord(path=row["path"], digest=row["digest"], updated_at=row.get("updated_at"))
            for row in rows
        ]
    )


@router.get("/documents/content", response_model=DocumentContentResponse)
async def get_document_content(
    path: str,
    pipeline: Pipeline = Depends(get_pipeline)
) -> DocumentContentResponse:  # type: ignore[override]
    """Get the full content of a document by its path."""
    doc = await pipeline.get_document_by_path(path)
    
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document not found: {path}")
    
    if "error" in doc:
        raise HTTPException(status_code=500, detail=f"Error loading document: {doc['error']}")
    
    return DocumentContentResponse(
        path=doc["path"],
        content=doc.get("content", ""),
        metadata=doc.get("metadata", {}),
        related_documents=doc.get("related_documents", []),
    )


@router.get("/documents/stats", response_model=DocumentStats)
async def get_document_statistics(pipeline: Pipeline = Depends(get_pipeline)) -> DocumentStats:  # type: ignore[override]
    """Get aggregated statistics about indexed documents grouped by type and project."""
    stats = await pipeline.get_document_stats()
    return DocumentStats(**stats)


@router.get("/chroma/stats", response_model=ChromaDBStats)
async def get_chromadb_stats(chroma_client: HttpClient = Depends(get_chroma_client)) -> ChromaDBStats:  # type: ignore[override]
    """Get statistics about ChromaDB collections including count and metadata."""
    collections = chroma_client.list_collections()
    
    collection_info = []
    for collection in collections:
        collection_info.append(
            ChromaCollectionInfo(
                name=collection.name,
                count=collection.count(),
                metadata=collection.metadata or {},
            )
        )
    
    return ChromaDBStats(
        total_collections=len(collections),
        collections=collection_info,
    )


@router.post("/metadata/generate", status_code=202)
async def generate_metadata(
    pipeline: Pipeline = Depends(get_pipeline),
    incremental: bool = False,
) -> dict[str, str]:  # type: ignore[override]
    """Manually trigger metadata generation for the document corpus.
    
    Args:
        incremental: If True, update existing metadata; if False, regenerate from scratch
    """
    if not pipeline._metadata_client:
        raise HTTPException(
            status_code=503,
            detail="Metadata client not available. Check LLM configuration.",
        )
    
    await pipeline._generate_metadata(incremental=incremental)
    return {"status": "metadata-generation-complete", "incremental": str(incremental)}


@router.get("/metadata/summary")
async def get_metadata_summary(pipeline: Pipeline = Depends(get_pipeline)) -> dict[str, Any]:  # type: ignore[override]
    """Get a summary of the current corpus metadata."""
    if not pipeline._metadata_client:
        raise HTTPException(
            status_code=503,
            detail="Metadata client not available. Check LLM configuration.",
        )
    
    metadata = pipeline._metadata_client.load_metadata()
    
    if not metadata:
        return {"message": "No metadata available. Generate metadata first."}
    
    return {
        "summary": metadata.get("summary", ""),
        "entities": metadata.get("entities", {}),
        "topics": metadata.get("topics", []),
        "system": metadata.get("_system", {}),
    }

