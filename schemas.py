"""Pydantic models for request and response payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str = Field(..., description="Natural language query")
    top_k: Optional[int] = Field(default=None, ge=1)
    score_threshold: Optional[float] = Field(default=None, ge=0.001, le=1.0)
    metadata_filters: Dict[str, Any] | None = None
    use_mmr: Optional[bool] = None
    mmr_lambda: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class QueryResult(BaseModel):
    text: str
    score: float
    metadata: Dict[str, Any]


class QueryResponse(BaseModel):
    results: Optional[List[QueryResult]] = None
    answer: str = ""


class DocumentRecord(BaseModel):
    path: str
    digest: str
    updated_at: datetime | None = None


class DocumentList(BaseModel):
    documents: List[DocumentRecord]


class DocumentTypeStats(BaseModel):
    """Statistics for a specific document type."""
    extension: str
    count: int
    total_chunks: int
    sample_files: List[str] = Field(default_factory=list, description="Sample file paths")


class DocumentStats(BaseModel):
    """Aggregated statistics about indexed documents."""
    total_documents: int
    total_chunks: int
    by_type: List[DocumentTypeStats]
    by_project: Dict[str, int] = Field(default_factory=dict)


class ChromaCollectionInfo(BaseModel):
    """Information about a single ChromaDB collection."""
    name: str
    count: int
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChromaDBStats(BaseModel):
    """Statistics about ChromaDB instance."""
    total_collections: int
    collections: List[ChromaCollectionInfo]


class DocumentContentResponse(BaseModel):
    """Response containing the full content of a document."""
    path: str
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    related_documents: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Related documents like extracted images"
    )
