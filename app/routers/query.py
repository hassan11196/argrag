"""FastAPI router exposing ingestion and retrieval endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_llm_client, get_pipeline
from app.llm_client import LLMClient
from ingestion.pipeline import Pipeline
from schemas import DocumentList, DocumentRecord, DocumentStats, QueryRequest, QueryResponse, QueryResult

router = APIRouter(prefix="", tags=["retrieval"])


@router.get("/healthz")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/query", response_model=QueryResponse)
async def run_query(
    payload: QueryRequest,
    pipeline: Pipeline = Depends(get_pipeline),
    llm_client: LLMClient | None = Depends(get_llm_client),
) -> QueryResponse:  # type: ignore[override]
    if not payload.query.strip():
        raise HTTPException(status_code=400, detail="Query text must not be empty")
    results = await pipeline.query(payload)
    answer = None
    if llm_client:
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


@router.get("/documents", response_model=DocumentList)
async def list_indexed_documents(pipeline: Pipeline = Depends(get_pipeline)) -> DocumentList:  # type: ignore[override]
    rows = await pipeline.list_documents()
    return DocumentList(
        documents=[
            DocumentRecord(path=row["path"], digest=row["digest"], updated_at=row.get("updated_at"))
            for row in rows
        ]
    )


@router.get("/documents/stats", response_model=DocumentStats)
async def get_document_statistics(pipeline: Pipeline = Depends(get_pipeline)) -> DocumentStats:  # type: ignore[override]
    """Get aggregated statistics about indexed documents grouped by type and project."""
    stats = await pipeline.get_document_stats()
    return DocumentStats(**stats)
