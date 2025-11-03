"""Utility: re-parse existing metadata file's _raw_response into structured fields.

Run inside project environment where app settings/models are available, e.g.: 

python -m tools.update_metadata_from_raw

This will load the metadata JSON at /app/metadata/corpus_metadata.json (or the path configured in MetadataLLMClient), and if it finds a "_raw_response" field but missing structured fields like "summary"/"entities"/"topics", it will re-parse the raw markdown and overwrite the metadata file with structured keys.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from app.settings import get_settings
from ingestion.metadata_llm import MetadataLLMClient


def main() -> None:
    settings = get_settings()
    client = MetadataLLMClient(settings)
    meta_path = client._metadata_file
    if not meta_path.exists():
        print(f"Metadata file not found at {meta_path}")
        return
    
    with open(meta_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    
    raw = metadata.get("_raw_response")
    if not raw:
        print("No _raw_response found in metadata; nothing to do.")
        return
    
    parsed = client._parse_metadata_response(raw, metadata)
    # preserve existing _system but update parsed fields
    parsed.setdefault("_system", metadata.get("_system", {}))
    
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(parsed, f, indent=2, ensure_ascii=False)
    
    print(f"Re-wrote metadata with parsed fields to {meta_path}")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
