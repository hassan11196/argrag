"""Lightweight Gemma-based LLM client integration."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Iterable, List, TYPE_CHECKING
from urllib.parse import urlparse, urlunparse

import httpx
import requests

from app.settings import AppSettings

if TYPE_CHECKING:  # pragma: no cover - import for type checking only
    from ingestion.pipeline import QueryResult as PipelineQueryResult


_DEFAULT_SYSTEM_PROMPT = (
    "You are the ArgRag AI assistant, providing accurate and concise answers based on the provided context and corpus.\n",
    "Use only the supplied context snippets from the company's documents, knowledge base, and "
    "internal initiatives when forming answers. Follow these rules:\n"
    "1. Lead with a direct answer in one or two sentences.\n"
    "2. Use concise bullet lists for enumerations or multi-part replies.\n"
    "3. Cite each factual statement with the source number from the context (e.g., Source 2).\n"
    "4. If the context does not contain the needed evidence, respond exactly with 'Unfortunately, I do not have enough information to answer based on the context.'\n"
    "5. Do not speculate, and never include information that is absent from the provided snippets."
    "6. Make sure the answers are specific and generic, Critical thinking is required",
    "7. While answering list or filtering type of questions, make sure to include all possible options but make sure they are all of the same category.\n"
    "8. Understand that the Internal folder contains sensitive company information and should be referenced appropriately in responses. All the projects are in their own relevant folders such as AquaSentinel, EcoFlex, etc.\n",
    "9. Make sure the response contains all ascii characters only.\n",
)

_DEFAULT_FALLBACK_RESPONSE = "sadly, I do not have enough information to answer."


class LLMClient:
    """Async client for querying a Gemma 3 4B compatible endpoint (e.g., Ollama)."""

    DEFAULT_FALLBACK_RESPONSE: str = _DEFAULT_FALLBACK_RESPONSE
    FAILURE_FALLBACK_RESPONSE: str = "I'm sorry, I cannot connect to the language model service at this time."
    EMPTY_FALLBACK_RESPONSE: str = "I could not get a response from the language model."

    def __init__(self, settings: AppSettings) -> None:
        if not settings.llm_endpoint:
            raise ValueError("LLM endpoint must be configured before creating LLMClient")
        self._base_endpoint = settings.llm_endpoint.rstrip("/")
        self._endpoints = self._build_endpoint_candidates(self._base_endpoint)
        self._model = settings.llm_model
        self._timeout = settings.llm_timeout_seconds or 60
        self._context_limit = max(1, settings.llm_context_limit)
        self._max_context_chars = max(200, settings.llm_max_context_chars)
        self._system_prompt = settings.llm_system_prompt or _DEFAULT_SYSTEM_PROMPT
        self._logger = logging.getLogger(__name__)
        self.pull_model()

    def pull_model(self) -> None:
        try:
            response = requests.post(
                f"{self._base_endpoint}/api/pull",
                json={"model": self._model},
                timeout=self._timeout,
            )
            response.raise_for_status()
            self._logger.info(
                "Successfully pulled LLM model '%s' from endpoint '%s'",
                self._model,
                self._base_endpoint,
            )
        except requests.RequestException as exc:  # pragma: no cover - network guard
            self._logger.warning(
                "Failed to pull LLM model '%s' from endpoint '%s': %s",
                self._model,
                self._base_endpoint,
                exc,
            )

    async def generate_answer(
        self,
        query: str,
        results: Iterable["PipelineQueryResult"],
    ) -> str | None:
        material = list(results)
        if not material:
            self._logger.debug("No retrieval context available; returning default fallback response.")
            return self.DEFAULT_FALLBACK_RESPONSE

        snippets = self._build_context_snippets(material)
        if not snippets:
            self._logger.debug("Context snippets empty after filtering; returning default fallback response.")
            return self.DEFAULT_FALLBACK_RESPONSE

        prompt = self._build_prompt(snippets)
        self._logger.debug(f"Built prompt with {len(snippets)} snippets, total length: {len(prompt)} chars")
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": self._system_prompt},
                {
                    "role": "user",
                    "content": self._compose_user_message(query, prompt),
                },
            ],
            "stream": False,
        }
        self._logger.debug(f"Sending LLM request with query length: {len(query)}, prompt length: {len(prompt)}")
        last_error: Exception | None = None
        for endpoint in self._endpoints:
            response = None
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    self._logger.debug("Sending request to endpoint: %s", f"{endpoint}/api/chat")
                    response = await client.post(f"{endpoint}/api/chat", json=payload)
                    response.raise_for_status()
            except (httpx.HTTPError, asyncio.TimeoutError) as exc:  # pragma: no cover - network guard
                last_error = exc
                response_payload = None
                if response is not None:
                    try:
                        response_payload = response.json()
                    except (ValueError, TypeError):  # pragma: no cover - defensive guard
                        response_payload = None
                self._logger.warning(
                    "LLM request failed (endpoint=%s, model=%s, error=%s, error_type=%s, response=%s)",
                    endpoint,
                    self._model,
                    str(exc),
                    type(exc).__name__,
                    response_payload,
                )
                continue
            except Exception as exc:  # pragma: no cover - catch any other errors
                last_error = exc
                self._logger.error(
                    "Unexpected error during LLM request (endpoint=%s, model=%s, error=%s, error_type=%s)",
                    endpoint,
                    self._model,
                    str(exc),
                    type(exc).__name__,
                    exc_info=True,
                )
                continue
            content = self._extract_content(response.json())
            if not content:
                self._logger.debug("LLM returned empty content; falling back to empty-response message.")
                return self.EMPTY_FALLBACK_RESPONSE
            cleaned = content.strip()
            return cleaned or self.DEFAULT_FALLBACK_RESPONSE

        if last_error is not None:
            return self.FAILURE_FALLBACK_RESPONSE
        return self.EMPTY_FALLBACK_RESPONSE

    def _build_context_snippets(
        self,
        results: Iterable["PipelineQueryResult"],
    ) -> List[str]:
        snippets: List[str] = []
        for idx, item in enumerate(results, start=1):
            if idx > self._context_limit:
                break
            text = (item.text or "").strip()
            if not text:
                continue
            snippet = text[: self._max_context_chars]
            metadata_text = self._format_metadata(item.metadata)
            header = f"Source {idx} (score={item.score:.3f})"
            if metadata_text:
                header = f"{header}\nMetadata: {metadata_text}"
            snippets.append(f"{header}\n{snippet}")
        return snippets

    def _build_prompt(self, snippets: List[str]) -> str:
        return "\n\n---\n\n".join(snippets)

    def _compose_user_message(self, query: str, context_block: str) -> str:
        instructions = (
            "Answer the question using only the numbered context snippets. "
            "Cite the relevant sources by their index (e.g., Source 1). "
            "If the context does not contain the answer, respond with 'I do not have enough "
            "information to answer based on the context.'"
        )
        question = query.strip()
        return (
            f"Question:\n{question}"
            f"\n\nContext:\n{context_block}"
            f"\n\nInstructions:\n{instructions}"
        )

    def _extract_content(self, payload: dict) -> str | None:
        message = payload.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str):
                return content
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                text = first.get("text") or first.get("message", {}).get("content")
                if isinstance(text, str):
                    return text
        content = payload.get("output") or payload.get("response")
        if isinstance(content, str):
            return content
        return None

    def _build_endpoint_candidates(self, base_endpoint: str) -> List[str]:
        candidates = [base_endpoint]
        try:
            parsed = urlparse(base_endpoint)
        except ValueError:  # pragma: no cover - defensive guard
            return candidates
        hostname = parsed.hostname or ""
        if hostname in {"localhost", "127.0.0.1"}:
            replacement_host = "host.docker.internal"
            netloc = replacement_host
            if parsed.port:
                netloc = f"{replacement_host}:{parsed.port}"
            alternative = urlunparse(parsed._replace(netloc=netloc))
            if alternative not in candidates:
                candidates.append(alternative)
        return candidates

    def _format_metadata(self, metadata: Dict[str, Any] | None) -> str:
        if not metadata:
            return ""
        preferred_order = [
            "source_path",
            "project",
            "category",
            "hierarchy",
            "sub_path",
            "subject",
            "from",
            "date",
            "title",
            "file_name",
            "relative_dir",
            "rank",
        ]
        fragments: List[str] = []
        seen = set()
        for key in preferred_order:
            value = metadata.get(key)
            normalized = self._normalize_metadata_value(value)
            if normalized:
                fragments.append(f"{key}={normalized}")
                seen.add(key)
        for key, value in metadata.items():
            if key in seen:
                continue
            normalized = self._normalize_metadata_value(value)
            if normalized:
                fragments.append(f"{key}={normalized}")
        return "; ".join(fragments)

    def _normalize_metadata_value(self, value: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            text = str(value).strip()
            return text or None
        if isinstance(value, (list, tuple, set)):
            merged = ", ".join(str(item).strip() for item in value if str(item).strip())
            return merged or None
        if isinstance(value, dict):
            merged = ", ".join(
                f"{k}:{v}" for k, v in value.items() if v is not None and str(v).strip()
            )
            return merged or None
        text = str(value).strip()
        return text or None