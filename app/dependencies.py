"""Shared dependency wiring for the FastAPI application."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import lru_cache
import logging
from pathlib import Path

from chromadb import HttpClient
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
import yaml

from app.llm_client import LLMClient
from app.settings import get_settings
from app.query_augmentation import QueryAugmentationClient
from ingestion.pipeline import Pipeline
from ingestion.loader import load_document, set_vision_client, set_processed_data_dir
from ingestion.vision_client import VisionClient
from ingestion.metadata_llm import MetadataLLMClient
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
_vision_client: VisionClient | None = None
_metadata_client: MetadataLLMClient | None = None
_query_augmentation_client: QueryAugmentationClient | None = None


def _initialize_vision_client() -> None:
    """Initialize vision client from config and set in loader module."""
    global _vision_client
    
    if _vision_client is not None:
        return
    
    settings = get_settings()
    config_data = settings._load_config_yaml()
    
    if not config_data:
        logging.getLogger(__name__).warning("No config file loaded, vision processing disabled")
        return
    
    vision_config = config_data.get("llm", {}).get("vision_model", {})
    
    if not vision_config:
        logging.getLogger(__name__).warning("No vision model config found, vision processing disabled")
        return
    
    try:
        _vision_client = VisionClient(
            endpoint=vision_config.get("endpoint", "http://localhost:11434"),
            model=vision_config.get("model", "qwen2-vl:8b"),
            timeout=vision_config.get("timeout_seconds", 120),
            max_image_size_mb=vision_config.get("max_image_size_mb", 100),
            prompt_template=vision_config.get("prompt", ""),
        )
        
        # Set in loader module
        set_vision_client(_vision_client)
        
        # Set processed data directory
        ingestion_config = config_data.get("ingestion", {})
        processed_dir = ingestion_config.get("processed_data_dir", "data/processed")
        set_processed_data_dir(processed_dir)
        
        logging.getLogger(__name__).info("Vision client initialized successfully")
    
    except Exception as e:
        logging.getLogger(__name__).error("Failed to initialize vision client: %s", e)
        _vision_client = None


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
    global _pipeline, _metadata_client
    if _pipeline is None:
        async with _pipeline_lock:
            if _pipeline is None:
                # Initialize vision client first
                _initialize_vision_client()
                
                # Initialize metadata client
                settings = get_settings()
                if _metadata_client is None:
                    try:
                        _metadata_client = MetadataLLMClient(settings)
                        logging.getLogger(__name__).info("Metadata client initialized")
                    except Exception as e:
                        logging.getLogger(__name__).warning(
                            "Failed to initialize metadata client: %s", e
                        )
                        _metadata_client = None
                
                bundle = get_resource_bundle()
                collection = get_collection(bundle.chroma, settings.chroma_collection)
                _pipeline = Pipeline(
                    settings=settings,
                    loader=load_document,
                    session_factory=bundle.session_factory,
                    collection=collection,
                    embedder=bundle.embedder,
                    metadata_client=_metadata_client,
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


def get_query_augmentation_client() -> QueryAugmentationClient | None:
    """Get or create the query augmentation client with metadata context."""
    global _query_augmentation_client, _metadata_client
    
    settings = get_settings()
    if not settings.llm_endpoint:
        return None
    
    if _query_augmentation_client is None:
        try:
            # Initialize metadata client if needed
            if _metadata_client is None:
                _metadata_client = MetadataLLMClient(settings)
            
            # Get metadata summary
            metadata_summary = _metadata_client.get_metadata_summary()
            
            # Create query augmentation client
            _query_augmentation_client = QueryAugmentationClient(
                settings,
                metadata_summary=metadata_summary,
            )
            logging.getLogger(__name__).info("Query augmentation client initialized")
            
        except Exception as e:
            logging.getLogger(__name__).warning(
                "Failed to initialize query augmentation client: %s", e
            )
            return None
    
    return _query_augmentation_client


def get_chroma_client() -> HttpClient:
    """Get the ChromaDB client instance."""
    bundle = get_resource_bundle()
    return bundle.chroma

