"""Query augmentation client using metadata and LLM enhancement."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

import httpx

from app.settings import AppSettings


class QueryAugmentationClient:
    """Client for augmenting user queries using corpus metadata and LLM enhancement."""

    def __init__(self, settings: AppSettings, metadata_summary: str = "") -> None:
        """Initialize the query augmentation client.
        
        Args:
            settings: Application settings
            metadata_summary: Summary of corpus metadata for context
        """
        self._logger = logging.getLogger(__name__)
        
        # Load query enhancement config from YAML
        config = settings._load_config_yaml()
        query_config = config.get("llm", {}).get("query_enhancement_model", {})
        
        self._endpoint = query_config.get("endpoint", settings.llm_endpoint or "http://ollama:11434")
        self._model = query_config.get("model", "qwen2.5:3b")
        self._timeout = query_config.get("timeout_seconds", 30)
        self._prompt_template = query_config.get("prompt", self._default_prompt())
        
        self._metadata_summary = metadata_summary
        self._cache: Dict[str, str] = {}  # Simple cache for augmented queries
        
        self._logger.info(
            "Initialized QueryAugmentationClient with model '%s' at endpoint '%s'",
            self._model,
            self._endpoint,
        )

    @staticmethod
    def _default_prompt() -> str:
        return """You are a query optimization assistant. Enhance the user's query for better semantic search results.

Original query: {query}

Available corpus context:
{metadata}

Generate an improved version that:
1. Expands abbreviations and acronyms relevant to GreenHorizon projects (AquaSentinel, EcoFlex)
2. Adds relevant synonyms and related terms
3. Clarifies ambiguous terms based on the corpus context
4. Maintains the original intent and scope
5. Uses terminology found in the document corpus
6. For "emails from X" queries, include variations like "From: X", "sender X", "X <email>"
7. For "list all" queries, include comprehensive listing terms

Return ONLY the enhanced query text, nothing else."""

    def update_metadata_summary(self, metadata_summary: str) -> None:
        """Update the metadata summary used for query augmentation.
        
        Args:
            metadata_summary: New metadata summary
        """
        self._metadata_summary = metadata_summary
        self._cache.clear()  # Clear cache when metadata changes
        self._logger.info("Updated metadata summary, cleared query cache")

    async def augment_query(self, query: str, use_llm: bool = True) -> str:
        """Augment a user query for better retrieval.
        
        Args:
            query: Original user query
            use_llm: Whether to use LLM for enhancement (if False, only basic expansion)
            
        Returns:
            Augmented query string
        """
        if not query or not query.strip():
            return query
        
        # Check cache
        cache_key = f"{query}:{use_llm}"
        if cache_key in self._cache:
            self._logger.debug("Using cached augmented query")
            return self._cache[cache_key]
        
        # Apply basic augmentation first
        augmented = self._basic_augmentation(query)
        
        # Apply LLM enhancement if enabled
        if use_llm:
            try:
                augmented = await self._llm_augmentation(augmented)
            except Exception as e:
                self._logger.warning("LLM augmentation failed, using basic augmentation: %s", e)
        
        # Cache result
        self._cache[cache_key] = augmented
        if len(self._cache) > 1000:  # Prevent cache from growing too large
            self._cache.clear()
        
        self._logger.info("Augmented query: '%s' -> '%s'", query, augmented)
        return augmented

    def _basic_augmentation(self, query: str) -> str:
        """Apply basic query augmentation without LLM.
        
        This includes:
        - Expanding common abbreviations
        - Adding project-specific terms
        - Handling "emails from" queries
        
        Args:
            query: Original query
            
        Returns:
            Augmented query
        """
        query_lower = query.lower()
        expansions = []
        
        # Handle "emails from X" or "all emails sent by X" queries
        import re
        if "email" in query_lower and any(phrase in query_lower for phrase in ["from", "sent by", "by"]):
            # Extract person name
            patterns = [
                r'emails?\s+(?:sent\s+)?(?:by|from)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
                r'(?:by|from)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
            ]
            for pattern in patterns:
                match = re.search(pattern, query)
                if match:
                    name = match.group(1)
                    # Add explicit search terms
                    expansions.append(f"From: {name}")
                    expansions.append(f"{name}@greenhorizon")
                    expansions.append(f"sender {name}")
                    expansions.append(f"author {name}")
                    break
        
        # Expand common abbreviations
        abbreviations = {
            "aqua": "AquaSentinel water monitoring",
            "eco": "EcoFlex energy management",
            "r&d": "research and development R&D",
            "ui": "user interface UI UX",
            "ux": "user experience UX UI",
            "ppt": "PowerPoint presentation",
            "pptx": "PowerPoint presentation",
            "doc": "document",
        }
        
        for abbr, expansion in abbreviations.items():
            if abbr in query_lower and expansion.lower() not in query_lower:
                expansions.append(expansion)
        
        # Add project context if mentioned
        if "aquasentinel" in query_lower or "aqua" in query_lower:
            if "water" not in query_lower:
                expansions.append("water monitoring sensors")
        
        if "ecoflex" in query_lower or "eco" in query_lower:
            if "energy" not in query_lower:
                expansions.append("energy efficiency management")
        
        # Combine original query with expansions
        if expansions:
            return f"{query} {' '.join(expansions)}"
        
        return query

    async def _llm_augmentation(self, query: str) -> str:
        """Use LLM to augment the query with metadata context.
        
        Args:
            query: Query to augment (may already have basic augmentation)
            
        Returns:
            LLM-enhanced query
        """
        # Build prompt with metadata context
        prompt = self._prompt_template.format(
            query=query,
            metadata=self._metadata_summary or "No metadata available.",
        )
        
        # Call LLM
        payload = {
            "model": self._model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "stream": False,
        }
        
        self._logger.debug(
            "Calling query augmentation LLM: endpoint=%s, model=%s",
            self._endpoint,
            self._model,
        )
        
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.post(
                    f"{self._endpoint}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
                
                # Extract content
                content = self._extract_content(result)
                if not content:
                    self._logger.warning("Empty response from LLM, using original query")
                    return query
                
                # Clean up the response
                augmented = content.strip()
                
                # Validate the augmented query
                if not augmented or len(augmented) > len(query) * 5:
                    # If too long or empty, return original
                    self._logger.warning(
                        "Augmented query invalid (length=%d), using original",
                        len(augmented),
                    )
                    return query
                
                return augmented
                
        except Exception as e:
            self._logger.error("LLM augmentation failed: %s", e)
            raise

    def _extract_content(self, payload: dict) -> str | None:
        """Extract content from LLM response payload."""
        # Try Ollama format
        message = payload.get("message")
        if isinstance(message, dict):
            content = message.get("content")
            if isinstance(content, str):
                return content
        
        # Try OpenAI format
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            first = choices[0]
            if isinstance(first, dict):
                text = first.get("text") or first.get("message", {}).get("content")
                if isinstance(text, str):
                    return text
        
        return None

    def get_query_suggestions(self, query: str) -> list[str]:
        """Get alternative query suggestions based on metadata.
        
        Args:
            query: Original query
            
        Returns:
            List of suggested alternative queries
        """
        suggestions = []
        query_lower = query.lower()
        
        # Suggest project-specific variations
        if "project" in query_lower or "list" in query_lower:
            suggestions.extend([
                "AquaSentinel water monitoring project",
                "EcoFlex energy management project",
                "internal initiatives and projects",
            ])
        
        # Suggest document type variations
        if "email" in query_lower:
            suggestions.append("correspondence and communications")
        
        if "presentation" in query_lower:
            suggestions.append("pitch decks and demo presentations")
        
        # Suggest person-related variations
        if "who" in query_lower or "from" in query_lower:
            suggestions.append("emails and communications from team members")
        
        return suggestions[:5]  # Limit to top 5 suggestions
