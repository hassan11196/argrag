"""Shared dependency wiring for the FastAPI application."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache
import logging

from chromadb import HttpClient
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.llm_client import LLMClient
from app.settings import get_settings
from ingestion.pipeline import Pipeline
from ingestion.loader import load_document
from storage.chroma_client import get_collection
from storage.postgres import ensure_schema


@dataclass(frozen=True)
class ResourceBundle:
    engine: Engine
    session_factory: sessionmaker
    chroma: HttpClient
    embedder: SentenceTransformer


_engine: Engine | None = None
_session_factory: sessionmaker | None = None
_chroma: HttpClient | None = None
_embedder: SentenceTransformer | None = None
_pipeline: Pipeline | None = None
_pipeline_lock = asyncio.Lock()
_llm_client: LLMClient | None = None


@lru_cache(maxsize=1)
def get_resource_bundle() -> ResourceBundle:
    settings = get_settings()
    global _engine, _session_factory, _chroma, _embedder

    if _engine is None:
        _engine = create_engine(str(settings.database_url))
        _session_factory = sessionmaker(bind=_engine)
        ensure_schema(_engine)

    if _chroma is None:
        chroma_kwargs: dict[str, object] = {}
        if settings.chroma_server_token:
            try:
                __import__("chromadb.auth.token")
            except ImportError:  # pragma: no cover - defensive guard
                logging.getLogger(__name__).warning(
                    "CHROMA_SERVER_TOKEN provided but chromadb auth extras are missing; "
                    "continuing without authentication."
                )
            else:
                chroma_kwargs["settings"] = ChromaSettings(
                    chroma_client_auth_provider="chromadb.auth.token.TokenAuthClientProvider",
                    chroma_client_auth_credentials=settings.chroma_server_token,
                )
        _chroma = HttpClient(host=settings.chroma_host, port=settings.chroma_port, **chroma_kwargs)
        get_collection(_chroma, settings.chroma_collection)

    if _embedder is None:
        _embedder = SentenceTransformer(settings.embedding_model)

    return ResourceBundle(
        engine=_engine,
        session_factory=_session_factory,
        chroma=_chroma,
        embedder=_embedder,
    )


async def get_pipeline() -> Pipeline:
    global _pipeline
    if _pipeline is None:
        async with _pipeline_lock:
            if _pipeline is None:
                settings = get_settings()
                bundle = get_resource_bundle()
                collection = get_collection(bundle.chroma, settings.chroma_collection)
                _pipeline = Pipeline(
                    settings=settings,
                    loader=load_document,
                    session_factory=bundle.session_factory,
                    collection=collection,
                    embedder=bundle.embedder,
                )
    return _pipeline


def get_db_session() -> Session:
    bundle = get_resource_bundle()
    return bundle.session_factory()


def get_llm_client() -> LLMClient | None:
    global _llm_client
    settings = get_settings()
    if not settings.llm_endpoint:
        return None
    if _llm_client is None:
        try:
            _llm_client = LLMClient(settings)
        except ValueError:  # pragma: no cover - defensive guard
            return None
    return _llm_client
