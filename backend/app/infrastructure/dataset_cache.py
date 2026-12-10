from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from typing import Literal

import polars as pl

from app.domain.interfaces import CachedTableEntry


class InMemoryPolarsDatasetCache:
    """SRP / OCP / LSP: caché en memoria thread-safe con política LRU y TTL para DataFrames Polars."""

    def __init__(self, max_entries: int = 12, ttl_seconds: float = 1800.0) -> None:
        self._max_entries = max(1, int(max_entries))
        self._ttl_seconds = max(1.0, float(ttl_seconds))
        self._entries: OrderedDict[str, CachedTableEntry] = OrderedDict()
        self._lock = threading.RLock()

    def put(
        self,
        filename: str,
        file_format: Literal["xlsx", "xlsm", "xls", "csv"],
        sheet_names: list[str],
        selected_sheet: str,
        frame: pl.DataFrame,
    ) -> CachedTableEntry:
        now = time.monotonic()
        dataset_id = uuid.uuid4().hex
        entry = CachedTableEntry(
            dataset_id=dataset_id,
            filename=filename,
            file_format=file_format,
            sheet_names=list(sheet_names),
            selected_sheet=selected_sheet,
            frame=frame,
            created_at=now,
            last_accessed_at=now,
        )
        with self._lock:
            self._evict_expired(now)
            self._entries[dataset_id] = entry
            self._entries.move_to_end(dataset_id)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)
        return entry

    def get(
        self,
        dataset_id: str,
        sheet_name: str | None = None,
    ) -> CachedTableEntry | None:
        now = time.monotonic()
        with self._lock:
            self._evict_expired(now)
            entry = self._entries.get(dataset_id)
            if entry is None:
                return None
            if sheet_name is not None and sheet_name != entry.selected_sheet:
                return None
            entry.last_accessed_at = now
            self._entries.move_to_end(dataset_id)
            return entry

    def delete(self, dataset_id: str) -> None:
        with self._lock:
            self._entries.pop(dataset_id, None)

    def size(self) -> int:
        now = time.monotonic()
        with self._lock:
            self._evict_expired(now)
            return len(self._entries)

    def _evict_expired(self, now: float) -> None:
        expired_ids = [
            key
            for key, item in self._entries.items()
            if (now - item.last_accessed_at) > self._ttl_seconds
        ]
        for key in expired_ids:
            self._entries.pop(key, None)
