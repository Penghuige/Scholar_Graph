from __future__ import annotations

import asyncio
import hashlib
import pickle
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class CacheEntry:
    value: Any
    expires_at: float


class TTLCache:
    def __init__(self, ttl_seconds: int = 1800, persist_dir: str | Path | None = None) -> None:
        self.ttl_seconds = ttl_seconds
        self._store: dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self.persist_dir = Path(persist_dir) if persist_dir else None
        if self.persist_dir is not None:
            self.persist_dir.mkdir(parents=True, exist_ok=True)

    async def get(self, key: str) -> Any | None:
        async with self._lock:
            entry = self._store.get(key)
            if entry is not None:
                if entry.expires_at < time.time():
                    self._store.pop(key, None)
                    self._delete_persisted(key)
                    return None
                return entry.value

            persisted = self._load_persisted(key)
            if persisted is None:
                return None
            if persisted.expires_at < time.time():
                self._delete_persisted(key)
                return None
            self._store[key] = persisted
            return persisted.value

    async def set(self, key: str, value: Any, ttl_seconds: int | None = None) -> None:
        ttl = ttl_seconds or self.ttl_seconds
        async with self._lock:
            entry = CacheEntry(value=value, expires_at=time.time() + ttl)
            self._store[key] = entry
            self._persist(key, entry)

    def _persist(self, key: str, entry: CacheEntry) -> None:
        if self.persist_dir is None:
            return
        try:
            self._path_for(key).write_bytes(pickle.dumps(entry, protocol=pickle.HIGHEST_PROTOCOL))
        except Exception:
            return

    def _load_persisted(self, key: str) -> CacheEntry | None:
        if self.persist_dir is None:
            return None
        path = self._path_for(key)
        if not path.exists():
            return None
        try:
            raw = path.read_bytes()
            entry = pickle.loads(raw)
        except Exception:
            try:
                path.unlink(missing_ok=True)
            except Exception:
                pass
            return None
        if not isinstance(entry, CacheEntry):
            return None
        return entry

    def _delete_persisted(self, key: str) -> None:
        if self.persist_dir is None:
            return
        try:
            self._path_for(key).unlink(missing_ok=True)
        except Exception:
            return

    def _path_for(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self.persist_dir / f"{digest}.cache"
