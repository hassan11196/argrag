"""Core ingestion pipeline with incremental updates."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, TYPE_CHECKING

from chromadb import Collection
from sentence_transformers import SentenceTransformer
from watchfiles import Change
import numpy as np

from app.settings import AppSettings
from ingestion.loader import Document
from schemas import QueryRequest
from storage.postgres import clear_all_documents, delete_document, get_document, list_documents as list_docs, upsert_document

if TYPE_CHECKING:
    from ingestion.metadata_llm import MetadataLLMClient


@dataclass
class QueryResult:
    text: str
    score: float
    metadata: dict


class Pipeline:
    """Coordinates ingestion, storage, and retrieval."""

    def __init__(
        self,
        settings: AppSettings,
        loader: Callable[[Path], Document],
        session_factory,
        collection: Collection,
        embedder: SentenceTransformer,
        metadata_client: "MetadataLLMClient | None" = None,
    ) -> None:
        self._settings = settings
        self._loader = loader
        self._session_factory = session_factory
        self._collection = collection
        self._embedder = embedder
        self._metadata_client = metadata_client
        self._lock = asyncio.Lock()
        self._pending_metadata_update = False

    async def run_full(self) -> None:
        paths = self._discover_files()
        print(f"=== Starting full ingestion: found {len(paths)} files ===")
        async with self._lock:
            processed = 0
            for path in paths:
                await asyncio.to_thread(self._process_path, path)
                processed += 1
                if processed % 50 == 0:
                    print(f"=== Processed {processed}/{len(paths)} files ===")
        print(f"=== Completed full ingestion: processed {processed} files ===")
        
        # Generate metadata after full ingestion
        if self._metadata_client:
            print("=== Generating corpus metadata ===")
            await self._generate_metadata(incremental=False)

    async def handle_changes(self, changes: Iterable[tuple[Change, Path]]) -> None:
        dedup: dict[Path, Change] = {}
        for change, path in changes:
            if change == Change.deleted:
                dedup[path] = Change.deleted
            elif dedup.get(path) != Change.deleted:
                dedup[path] = change
        if not dedup:
            return
        
        new_docs = []
        deleted_paths = []
        
        async with self._lock:
            for path, change in dedup.items():
                if change == Change.deleted:
                    await asyncio.to_thread(self._handle_deletion, path)
                    try:
                        relative_path = str(path.relative_to(self._settings.data_source_path))
                        deleted_paths.append(relative_path)
                    except ValueError:
                        pass
                else:
                    await asyncio.to_thread(self._process_path, path)
                    try:
                        relative_path = str(path.relative_to(self._settings.data_source_path))
                        with self._session_factory() as session:
                            doc = get_document(session, relative_path)
                            if doc:
                                new_docs.append(doc)
                    except ValueError:
                        pass
        
        # Update metadata incrementally if there were changes
        if self._metadata_client and (new_docs or deleted_paths):
            print(f"=== Updating metadata: {len(new_docs)} new, {len(deleted_paths)} deleted ===")
            await self._update_metadata_incremental(new_docs, deleted_paths)

    async def query(self, payload: QueryRequest) -> List[QueryResult]:
        defaults = self._settings.retrieval
        top_k = payload.top_k if payload.top_k is not None else defaults.top_k
        base_filters = _merge_filters(defaults.metadata_filters or {}, payload.metadata_filters or {})
        score_threshold = (
            payload.score_threshold
            if payload.score_threshold is not None
            else defaults.score_threshold
        )

        # Detect special query patterns and adjust retrieval
        query_lower = payload.query.lower()
        
        # For "list all projects" queries, increase retrieval significantly
        if any(phrase in query_lower for phrase in ["list all", "all projects", "all emails", "give me all"]):
            top_k = max(top_k, 50)
            score_threshold = max(0.2, score_threshold or 0.2)
        
        # For queries about specific people's emails, try metadata filtering
        if "emails" in query_lower and "from" in query_lower:
            # Extract name after "from" 
            import re
            match = re.search(r'from\s+([A-Z][a-z]+)', payload.query)
            if match:
                name = match.group(1)
                # Add to filters to search in 'from' field
                if base_filters is None:
                    base_filters = {}
                # Note: This will be used if chromadb supports it

        query_embedding = await asyncio.to_thread(
            self._embedder.encode,
            [payload.query],
            convert_to_numpy=True,
        )
        query_embedding_list = query_embedding.tolist() if hasattr(query_embedding, "tolist") else query_embedding
        query_vector = _extract_vector(query_embedding_list)
        query_kwargs = {
            "query_embeddings": query_embedding_list,
            "include": ["documents", "metadatas", "embeddings", "distances"],
        }
        if base_filters is not None:
            query_kwargs["where"] = base_filters
        use_mmr = payload.use_mmr if payload.use_mmr is not None else defaults.use_mmr
        if use_mmr:
            candidate_count = max(top_k * 4, top_k)
            query_kwargs["n_results"] = candidate_count
        else:
            query_kwargs["n_results"] = top_k

        results = self._collection.query(**query_kwargs)
        raw_documents = results.get("documents") or []
        raw_distances = results.get("distances") or []
        raw_metadatas = results.get("metadatas") or []
        raw_embeddings = results.get("embeddings") or []

        documents = list(raw_documents[0]) if raw_documents else []
        distances = list(raw_distances[0]) if raw_distances else []
        metadatas = list(raw_metadatas[0]) if raw_metadatas else []
        embeddings = list(raw_embeddings[0]) if raw_embeddings else []

        if documents and not distances:
            distances = [None] * len(documents)
        if documents and not embeddings:
            embeddings = [None] * len(documents)
        if documents and not metadatas:
            metadatas = [{} for _ in documents]

        if len(distances) < len(documents):
            distances.extend([None] * (len(documents) - len(distances)))
        if len(embeddings) < len(documents):
            embeddings.extend([None] * (len(documents) - len(embeddings)))
        while len(metadatas) < len(documents):
            metadatas.append({})
        has_embeddings = bool(embeddings and any(item is not None for item in embeddings))

        if use_mmr and documents:
            if has_embeddings:
                lambda_param = (
                    payload.mmr_lambda if payload.mmr_lambda is not None else defaults.mmr_lambda
                )
                indexed_embeddings = [
                    (idx, emb) for idx, emb in enumerate(embeddings) if emb is not None
                ]
                if indexed_embeddings:
                    dense_indices, dense_vectors = zip(*indexed_embeddings)
                    dense_vectors = list(dense_vectors)
                    selected_offsets = _apply_mmr(
                        query_vector,
                        dense_vectors,
                        lambda_param=lambda_param,
                        top_k=top_k,
                    )
                    selected_indices = [dense_indices[offset] for offset in selected_offsets]
                else:
                    selected_indices = list(range(min(len(documents), top_k)))
                documents = [documents[idx] for idx in selected_indices]
                distances = [distances[idx] for idx in selected_indices]
                metadatas = [metadatas[idx] for idx in selected_indices]
                embeddings = [embeddings[idx] for idx in selected_indices]
            else:
                documents = documents[:top_k]
                distances = distances[:top_k]
                metadatas = metadatas[:top_k]
                embeddings = embeddings[:top_k]
        else:
            documents = documents[:top_k]
            distances = distances[:top_k]
            metadatas = metadatas[:top_k]
            embeddings = embeddings[:top_k]

        output: List[QueryResult] = []
        for rank, (text, distance, metadata, embedding) in enumerate(zip(documents, distances, metadatas, embeddings), start=1):
            score = None
            if embedding is not None:
                similarity = _cosine_similarity(query_vector, embedding)
                score = max(0.0, min(1.0, (similarity + 1.0) / 2.0))
            elif distance is not None:
                try:
                    score = 1.0 - float(distance)
                except (TypeError, ValueError):
                    score = None
            if score is None:
                score = 0.0
            score = float(round(score, 4))
            if score_threshold is not None and score < score_threshold:
                continue
            enriched_metadata: Dict[str, Any] = dict(metadata or {})
            if distance is not None:
                try:
                    enriched_metadata["distance"] = float(distance)
                except (TypeError, ValueError):
                    pass
            enriched_metadata["rank"] = rank
            output.append(QueryResult(text=text, score=score, metadata=_prepare_metadata(enriched_metadata)))
        return output

    async def list_documents(self) -> List[dict]:
        with self._session_factory() as session:
            return list(list_docs(session))

    async def clear_and_reindex(self) -> Dict[str, Any]:
        """Clear all documents from both ChromaDB and PostgreSQL, then re-index everything.
        
        Returns:
            Dictionary with status information including counts of deleted and indexed documents.
        """
        print("=== Starting clear and re-index operation ===")
        
        async with self._lock:
            # Step 1: Get count of documents before clearing
            with self._session_factory() as session:
                docs_before = list(list_docs(session))
            docs_count_before = len(docs_before)
            print(f"=== Found {docs_count_before} documents to clear ===")
            
            # Step 2: Clear ChromaDB collection
            try:
                # ChromaDB doesn't have a clear method, so we'll delete the collection and recreate it
                collection_name = self._collection.name
                
                # Get the client from the collection
                chroma_client = self._collection._client
                
                # Delete the collection
                chroma_client.delete_collection(name=collection_name)
                print(f"=== Deleted ChromaDB collection '{collection_name}' ===")
                
                # Recreate the collection
                from storage.chroma_client import get_collection
                self._collection = get_collection(chroma_client, collection_name)
                print(f"=== Recreated ChromaDB collection '{collection_name}' ===")
                
            except Exception as e:
                print(f"=== ERROR clearing ChromaDB: {e} ===")
                logging.error("Failed to clear ChromaDB: %s", e, exc_info=True)
                raise RuntimeError(f"Failed to clear ChromaDB: {e}") from e
            
            # Step 3: Clear PostgreSQL
            try:
                with self._session_factory() as session:
                    deleted_count = clear_all_documents(session)
                    session.commit()
                print(f"=== Deleted {deleted_count} documents from PostgreSQL ===")
            except Exception as e:
                print(f"=== ERROR clearing PostgreSQL: {e} ===")
                logging.error("Failed to clear PostgreSQL: %s", e, exc_info=True)
                raise RuntimeError(f"Failed to clear PostgreSQL: {e}") from e
            
            # Step 4: Clear metadata if metadata client exists
            if self._metadata_client:
                try:
                    metadata_path = Path("metadata/corpus_metadata.json")
                    if metadata_path.exists():
                        metadata_path.unlink()
                        print("=== Cleared metadata file ===")
                except Exception as e:
                    print(f"=== WARNING: Failed to clear metadata: {e} ===")
                    logging.warning("Failed to clear metadata: %s", e)
        
        # Step 5: Re-index all documents
        print("=== Starting re-indexing ===")
        await self.run_full()
        
        # Step 6: Get final count
        with self._session_factory() as session:
            docs_after = list(list_docs(session))
        docs_count_after = len(docs_after)
        
        print(f"=== Clear and re-index complete: {docs_count_before} deleted, {docs_count_after} indexed ===")
        
        return {
            "status": "complete",
            "documents_deleted": docs_count_before,
            "documents_indexed": docs_count_after,
            "chroma_collection": self._collection.name,
        }

    async def get_document_by_path(self, path: str) -> Dict[str, Any] | None:
        """Get document metadata and content by path."""
        # First check if document exists in database
        with self._session_factory() as session:
            doc_record = get_document(session, path)
        
        if not doc_record:
            return None
        
        # Load the document content
        from ingestion.loader import load_document
        
        try:
            doc_path = Path(path)
            if not doc_path.is_absolute():
                # Try relative to data path
                doc_path = self._settings.data_source_path / path
            
            if not doc_path.exists():
                return {
                    "path": path,
                    "error": "File not found on disk",
                    "metadata": doc_record.get("metadata", {}),
                }
            
            # Load the document
            document = load_document(doc_path)
            
            return {
                "path": path,
                "content": document.text,
                "metadata": doc_record.get("metadata", {}),
                "related_documents": [
                    {
                        "path": str(related.path) if hasattr(related, 'path') else None,
                        "text": related.text[:500] + "..." if len(related.text) > 500 else related.text,
                        "metadata": related.metadata,
                    }
                    for related in document.related_documents
                ],
            }
        except Exception as e:
            logging.error("Error loading document %s: %s", path, e)
            return {
                "path": path,
                "error": str(e),
                "metadata": doc_record.get("metadata", {}),
            }

    async def get_document_stats(self) -> Dict[str, Any]:
        """Gather statistics about indexed documents."""
        with self._session_factory() as session:
            docs = list(list_docs(session))
        
        total_documents = len(docs)
        total_chunks = sum(doc.get("chunk_count", 0) for doc in docs)
        
        # Group by extension
        by_extension: Dict[str, List[dict]] = {}
        by_project: Dict[str, int] = {}
        
        for doc in docs:
            path = doc["path"]
            path_obj = Path(path)
            extension = path_obj.suffix.lower() or "no_extension"
            
            if extension not in by_extension:
                by_extension[extension] = []
            by_extension[extension].append(doc)
            
            # Extract project from path
            parts = path_obj.parts
            if len(parts) >= 2:
                project = parts[1]
                by_project[project] = by_project.get(project, 0) + 1
        
        # Build type stats
        type_stats = []
        for ext, docs_list in sorted(by_extension.items()):
            type_stats.append({
                "extension": ext,
                "count": len(docs_list),
                "total_chunks": sum(d.get("chunk_count", 0) for d in docs_list),
                "sample_files": [d["path"] for d in docs_list[:5]]
            })
        
        return {
            "total_documents": total_documents,
            "total_chunks": total_chunks,
            "by_type": type_stats,
            "by_project": by_project
        }

    async def _generate_metadata(self, incremental: bool = False) -> None:
        """Generate corpus metadata using the metadata LLM.
        
        Args:
            incremental: Whether to update existing metadata or regenerate
        """
        if not self._metadata_client:
            return
        
        try:
            # Get all documents
            with self._session_factory() as session:
                docs = list(list_docs(session))
            
            # Generate metadata
            await self._metadata_client.generate_metadata(docs, incremental=incremental)
            print("=== Metadata generation complete ===")
            
        except Exception as e:
            print(f"=== ERROR generating metadata: {e} ===")
            logging.error("Failed to generate metadata: %s", e, exc_info=True)

    async def _update_metadata_incremental(
        self,
        new_documents: List[Dict[str, Any]],
        deleted_paths: List[str],
    ) -> None:
        """Update metadata incrementally for new/deleted documents.
        
        Args:
            new_documents: List of newly added document records
            deleted_paths: List of paths for deleted documents
        """
        if not self._metadata_client:
            return
        
        try:
            # Get all current documents for checksum computation
            with self._session_factory() as session:
                all_docs = list(list_docs(session))
            
            await self._metadata_client.update_metadata_incremental(
                new_documents,
                deleted_paths,
                all_documents=all_docs,
            )
            print("=== Metadata update complete ===")
            
        except Exception as e:
            print(f"=== ERROR updating metadata: {e} ===")
            logging.error("Failed to update metadata: %s", e, exc_info=True)

    def _discover_files(self) -> List[Path]:
        root = Path(self._settings.data_source_path)
        print("Scanning data root %s exists=%s", root, root.exists())
        if not root.exists():
            return []
        included = []
        for pattern in self._settings.ingestion.include_globs:
            included.extend(root.glob(pattern))
        for pattern in self._settings.ingestion.image_globs:
            included.extend(root.glob(pattern))
        for pattern in self._settings.ingestion.archive_globs:
            included.extend(root.glob(pattern))
        unique = []
        seen = set()
        for path in included:
            if path.is_file() and path not in seen and self._should_consider(path):
                seen.add(path)
                unique.append(path)
        print("Discovered %d files for ingestion", len(unique))
        # log by extension counts
        ext_counts: Dict[str, int] = {}
        for path in unique:
            ext = path.suffix.lower() or "no_extension"
            ext_counts[ext] = ext_counts.get(ext, 0) + 1
        # sort by count desc
        ext_counts = dict(sorted(ext_counts.items(), key=lambda item: item[1], reverse=True))
        for ext, count in ext_counts.items():
            print(f" - {ext}: {count} files")
        return unique

    def _should_consider(self, path: Path) -> bool:
        try:
            relative = path.relative_to(self._settings.data_source_path)
        except ValueError:
            return False
        excluded = any(relative.match(pattern) for pattern in self._settings.ingestion.exclude_globs)
        if excluded:
            return False
        max_bytes = self._settings.ingestion.max_file_size_mb * 1024 * 1024
        if path.stat().st_size > max_bytes:
            return False
        return True

    def _process_path(self, path: Path) -> None:
        if not path.exists() or not self._should_consider(path):
            return
        digest = self._compute_digest(path)
        relative_path = str(path.relative_to(self._settings.data_source_path))
        with self._session_factory() as session:
            record = get_document(session, relative_path)
            if record and record.get("digest") == digest:
                return
        print(f"=== Processing {relative_path} ===")
        try:
            document = self._loader(path)
            chunks = self._chunk_text(document.text)
            if not chunks:
                print(f"=== WARNING: No chunks generated for {relative_path} ===")
                return
            embeddings = self._embedder.encode(chunks, convert_to_numpy=True)
            embeddings_list = embeddings.tolist() if hasattr(embeddings, "tolist") else embeddings
            chunk_ids = [f"{relative_path}::chunk-{idx}" for idx in range(len(chunks))]
            metadatas: List[Dict[str, Any]] = []
            derived_metadata = self._derive_path_metadata(relative_path)
            for idx, chunk in enumerate(chunks):
                base_metadata: Dict[str, Any] = {
                    **derived_metadata,
                    "source_path": relative_path,
                    "chunk_index": idx,
                    "digest": digest,
                    "word_count": len(chunk.split()),
                }
                base_metadata.update(document.metadata)
                metadatas.append(_prepare_metadata(base_metadata))
            self._collection.delete(where={"source_path": relative_path})
            self._collection.add(ids=chunk_ids, documents=chunks, embeddings=embeddings_list, metadatas=metadatas)
            print(f"=== Added {len(chunks)} chunks for {relative_path} ===")
            with self._session_factory() as session:
                upsert_document(
                    session=session,
                    path=relative_path,
                    digest=digest,
                    chunk_count=len(chunks),
                    meta=document.metadata,
                )
                session.commit()
        except Exception as e:
            print(f"=== ERROR processing {relative_path}: {e} ===")
            import traceback
            traceback.print_exc()

    def _handle_deletion(self, path: Path) -> None:
        try:
            relative_path = str(path.relative_to(self._settings.data_source_path))
        except ValueError:
            return
        self._collection.delete(where={"source_path": relative_path})
        with self._session_factory() as session:
            delete_document(session, relative_path)
            session.commit()

    def _chunk_text(self, text: str) -> List[str]:
        words = text.split()
        if not words:
            return []
        chunk_size = max(1, self._settings.ingestion.chunk_size)
        overlap = max(0, min(self._settings.ingestion.chunk_overlap, chunk_size - 1))
        step = max(1, chunk_size - overlap)
        chunks = []
        for start in range(0, len(words), step):
            end = start + chunk_size
            chunk = " ".join(words[start:end]).strip()
            if chunk:
                chunks.append(chunk)
        return chunks

    def _compute_digest(self, path: Path) -> str:
        algo = self._settings.ingestion.hash_algorithm or "sha256"
        try:
            hasher = hashlib.new(algo)
        except ValueError:
            hasher = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(8192), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    def _derive_path_metadata(self, relative_path: str) -> Dict[str, Any]:
        path_obj = Path(relative_path)
        parts = path_obj.parts
        metadata: Dict[str, Any] = {
            "source_path": relative_path,
            "file_name": path_obj.name,
            "file_stem": path_obj.stem,
        }
        if path_obj.parent and str(path_obj.parent) != ".":
            metadata["relative_dir"] = str(path_obj.parent)
        if parts:
            metadata["collection"] = parts[0]
        if len(parts) >= 2:
            project_segment = parts[1]
            metadata["project_slug"] = project_segment
            metadata["project"] = self._humanize_segment(project_segment)
        if len(parts) >= 3:
            category_segment = parts[2]
            metadata["category_slug"] = category_segment
            metadata["category"] = self._humanize_segment(category_segment)
        if len(parts) > 3:
            tail = parts[2:-1]
            if tail:
                metadata["sub_path"] = "/".join(tail)
        if len(parts) > 1:
            hierarchy = [self._humanize_segment(segment) for segment in parts[:-1]]
            metadata["hierarchy"] = " > ".join(hierarchy)
        return metadata

    @staticmethod
    def _humanize_segment(segment: str) -> str:
        cleaned = segment.replace("_", " ").replace("-", " ").strip()
        if not cleaned:
            return segment
        return cleaned[0].upper() + cleaned[1:]


def _apply_mmr(query_vector, document_embeddings, lambda_param: float, top_k: int) -> List[int]:
    """Select documents using Max Marginal Relevance."""

    if top_k <= 0:
        return []

    query = np.asarray(query_vector, dtype=np.float32)
    docs = np.asarray(document_embeddings, dtype=np.float32)
    if query.ndim == 2:
        query = query[0]
    if docs.ndim == 3:
        docs = docs[0]

    if docs.size == 0:
        return []

    query_norm = np.linalg.norm(query) + 1e-10
    doc_norms = np.linalg.norm(docs, axis=1) + 1e-10
    similarities = (docs @ query) / (doc_norms * query_norm)

    selected: List[int] = []
    candidates = list(range(len(docs)))

    while candidates and len(selected) < top_k:
        if not selected:
            best_idx = int(np.argmax(similarities[candidates]))
            selected.append(candidates.pop(best_idx))
            continue

        selected_embeds = docs[selected]
        selected_norms = np.linalg.norm(selected_embeds, axis=1) + 1e-10
        candidate_embeds = docs[candidates]
        candidate_norms = np.linalg.norm(candidate_embeds, axis=1) + 1e-10

        redundancy = (candidate_embeds @ selected_embeds.T) / (
            np.outer(candidate_norms, selected_norms) + 1e-10
        )
        max_redundancy = redundancy.max(axis=1)

        mmr_scores = lambda_param * similarities[candidates] - (1 - lambda_param) * max_redundancy
        best_idx = int(np.argmax(mmr_scores))
        selected.append(candidates.pop(best_idx))

    return selected


def _merge_filters(default_filters: Dict[str, Any], override_filters: Dict[str, Any]) -> Dict[str, Any] | None:
    merged: Dict[str, Any] = {}
    merged.update(default_filters or {})
    merged.update(override_filters or {})
    return _sanitize_filters(merged)


def _sanitize_filters(filters: Dict[str, Any]) -> Dict[str, Any] | None:
    cleaned: Dict[str, Any] = {}
    for key, value in (filters or {}).items():
        if isinstance(value, dict):
            inner = {k: v for k, v in value.items() if _is_filter_value_valid(v)}
            if inner:
                cleaned[key] = inner
        elif _is_filter_value_valid(value):
            cleaned[key] = value
    return cleaned or None


def _is_filter_value_valid(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str) and value.strip() == "":
        return False
    if isinstance(value, bytes) and value.strip() == b"":
        return False
    if isinstance(value, (list, tuple, set, dict)) and len(value) == 0:
        return False
    return True


def _prepare_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    for key, value in metadata.items():
        if value is None:
            continue
        if isinstance(value, (str, int, float, bool)):
            cleaned[key] = value
        else:
            text = str(value).strip()
            if text:
                cleaned[key] = text
    return cleaned


def _extract_vector(embedding) -> np.ndarray:
    array = np.asarray(embedding, dtype=np.float32)
    if array.ndim == 1:
        return array
    if array.ndim == 2:
        return array[0]
    if array.ndim == 3:
        return array[0][0]
    return array.reshape(-1)


def _cosine_similarity(query_vector, document_vector) -> float:
    query = _extract_vector(query_vector)
    document = _extract_vector(document_vector)
    query_norm = np.linalg.norm(query) + 1e-10
    document_norm = np.linalg.norm(document) + 1e-10
    return float(np.dot(query, document) / (query_norm * document_norm))
