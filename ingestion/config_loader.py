"""Configuration loader for ingestion pipeline."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict

import yaml

logger = logging.getLogger(__name__)


def load_config(config_path: Path | str = "config/settings.yaml") -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        Configuration dictionary
    """
    config_file = Path(config_path)
    
    if not config_file.exists():
        logger.warning("Config file not found: %s", config_path)
        return {}
    
    try:
        with config_file.open("r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
            return config or {}
    except Exception as e:
        logger.error("Failed to load config from %s: %s", config_path, e)
        return {}


def get_ingestion_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Extract ingestion-specific configuration."""
    return config.get("ingestion", {})


def get_llm_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Extract LLM configuration."""
    return config.get("llm", {})


def get_vision_model_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Extract vision model configuration."""
    return get_llm_config(config).get("vision_model", {})


def get_processed_data_dir(config: Dict[str, Any]) -> Path:
    """Get processed data directory from config."""
    ingestion = get_ingestion_config(config)
    dir_path = ingestion.get("processed_data_dir", "data/processed")
    return Path(dir_path)
