"""Helpers for working with ChromaDB collections."""

from __future__ import annotations

from chromadb import Collection, HttpClient


def get_collection(client: HttpClient, name: str) -> Collection:
    """Retrieve or create a Chroma collection with cosine similarity."""

    return client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})
