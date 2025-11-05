"""PostgreSQL persistence for document metadata."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional

from sqlalchemy import JSON, Column, DateTime, Integer, MetaData, String, Table, select
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.sql import func
import uuid


metadata = MetaData()

documents = Table(
    "documents",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    Column("path", String, unique=True, nullable=False),
    Column("digest", String, nullable=False),
    Column("chunk_count", Integer, nullable=False, default=0),
    Column("metadata", JSON, nullable=True),
    Column("updated_at", DateTime(timezone=True), server_default=func.now(), onupdate=func.now()),
)


def ensure_schema(engine: Engine) -> None:
    metadata.create_all(engine)


def get_document(session: Session, path: str) -> Optional[Dict[str, Any]]:
    stmt = select(documents).where(documents.c.path == path)
    result = session.execute(stmt).mappings().first()
    if result is None:
        return None
    return dict(result)


def upsert_document(session: Session, path: str, digest: str, chunk_count: int, meta: Dict[str, Any]) -> None:
    existing = get_document(session, path)
    payload = {
        "path": path,
        "digest": digest,
    "chunk_count": chunk_count,
        "metadata": meta,
    "updated_at": datetime.now(timezone.utc),
    }
    if existing:
        session.execute(documents.update().where(documents.c.path == path).values(**payload))
    else:
        payload["id"] = uuid.uuid4()
        session.execute(documents.insert().values(**payload))


def delete_document(session: Session, path: str) -> None:
    session.execute(documents.delete().where(documents.c.path == path))


def list_documents(session: Session) -> Iterable[Dict[str, Any]]:
    stmt = select(documents.c.path, documents.c.digest, documents.c.updated_at)
    for row in session.execute(stmt).mappings():
        yield dict(row)


def clear_all_documents(session: Session) -> int:
    """Delete all documents from the database. Returns the count of deleted documents."""
    result = session.execute(documents.delete())
    return result.rowcount if result.rowcount else 0
