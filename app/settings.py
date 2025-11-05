"""Application configuration management."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml
from pydantic import BaseModel, Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class IngestionSettings(BaseModel):
    include_globs: list[str] = Field(default_factory=lambda: ["**/*.txt", "**/*.md", "**/*.pdf"])
    image_globs: list[str] = Field(default_factory=lambda: ["**/*.png", "**/*.jpg", "**/*.jpeg"])
    archive_globs: list[str] = Field(default_factory=lambda: ["**/*.zip", "**/*.tar.gz", "**/*.tgz"])    
    exclude_globs: list[str] = Field(default_factory=list)
    chunk_size: int = 750
    chunk_overlap: int = 100
    max_file_size_mb: int = 20
    hash_algorithm: str = "sha256"
    watcher_poll_interval: float = 1.0


class RetrievalSettings(BaseModel):
    top_k: int = 5
    score_threshold: float | None = None
    metadata_filters: Dict[str, Any] = Field(default_factory=dict)
    use_mmr: bool = False
    mmr_lambda: float = 0.5
    rerank_model: str | None = None


class AppSettings(BaseSettings):
    """Load environment secrets and merge YAML-based tuning knobs."""

    database_url: PostgresDsn
    chroma_host: str = "chroma"
    chroma_port: int = 8000
    chroma_server_token: str | None = None
    chroma_collection: str = "greenhorizon"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    data_source_path: Path = Path("/data/source")
    watch_debounce_seconds: float = 2.0
    config_path: Path = Path("config/settings.yaml")
    # ollama llm endpoint
    llm_endpoint: str | None = "http://ollama:11434"
    llm_model: str = "gemma3:4b"
    llm_timeout_seconds: float = 60.0
    llm_context_limit: int = 5
    llm_system_prompt: str | None = None
    llm_max_context_chars: int = 1200

    ingestion: IngestionSettings = Field(default_factory=IngestionSettings)
    retrieval: RetrievalSettings = Field(default_factory=RetrievalSettings)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    def model_post_init(self, __context: Any) -> None:  # type: ignore[override]
        config_data = self._load_config_yaml()
        if config_data:
            if "ingestion" in config_data:
                self.ingestion = IngestionSettings(**config_data["ingestion"])
            if "retrieval" in config_data:
                self.retrieval = RetrievalSettings(**config_data["retrieval"])

    def _load_config_yaml(self) -> Dict[str, Any]:
        path = Path(self.config_path)
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    settings = AppSettings()
    _check_required(settings)
    return settings


def _check_required(settings: AppSettings) -> None:
    missing: list[str] = []
    required = {
        "database_url": settings.database_url,
    }
    for key, value in required.items():
        if value in (None, ""):
            missing.append(key)
    if missing:
        joined = ", ".join(missing)
        raise RuntimeError(f"Missing required environment variables: {joined}")


