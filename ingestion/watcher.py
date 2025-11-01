"""Filesystem watcher that triggers incremental ingestion."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Iterable, Tuple

from watchfiles import Change, awatch

from app.settings import AppSettings
from ingestion.pipeline import Pipeline


class Watcher:
    """Observes the source directory and schedules pipeline updates."""

    def __init__(self, settings: AppSettings, pipeline: Pipeline) -> None:
        self._settings = settings
        self._pipeline = pipeline
        self._stop_event = asyncio.Event()

    async def run(self) -> None:
        root = Path(self._settings.data_source_path)
        if not root.exists():
            try:
                root.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                pass
        debounce_ms = int(max(0.0, self._settings.watch_debounce_seconds) * 1000)
        step_ms = int(max(0.0, self._settings.ingestion.watcher_poll_interval) * 1000)
        async for changes in awatch(
            root,
            stop_event=self._stop_event,
            debounce=debounce_ms,
            step=step_ms,
        ):
            filtered = self._filter_changes(changes)
            if filtered:
                await self._pipeline.handle_changes(filtered)
            if self._stop_event.is_set():
                break

    def stop(self) -> None:
        self._stop_event.set()

    def _filter_changes(self, changes: Iterable[Tuple[Change, str]]) -> list[Tuple[Change, Path]]:
        allowed: list[Tuple[Change, Path]] = []
        root = Path(self._settings.data_source_path).resolve()
        for event, target in changes:
            candidate = Path(target).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                continue
            if candidate.is_dir():
                continue
            allowed.append((event, candidate))
        return allowed
