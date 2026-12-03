"""Cache abstraction for NASIM.

A minimal :class:`Cache` protocol with a thread-safe in-memory TTL
implementation. Backends for Redis or a database (for the serverless API in
Phase 2) implement the same protocol; call-sites must not care which backend
is in use.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Protocol, runtime_checkable

# Sensible default TTLs (seconds). Weather changes slowly; AQI model output
# even more slowly. Tune per call-site if needed.
WEATHER_TTL_SECONDS = 600  # 10 minutes (spec: 10-30 min)
AQI_TTL_SECONDS = 1800  # 30 minutes (spec: 30-60 min)


@runtime_checkable
class Cache(Protocol):
    """Minimal key/value cache with per-entry TTL."""

    def get(self, key: str) -> Any | None:
        """Return the cached value for ``key`` or ``None`` if missing/expired."""
        ...

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        """Store ``value`` under ``key`` for ``ttl_seconds``."""
        ...

    def delete(self, key: str) -> None:
        """Remove ``key`` if present (no error when missing)."""
        ...


class InMemoryCache:
    """Thread-safe in-memory cache with per-entry TTL.

    Entries are evicted lazily on read; this is the right trade-off for the
    short-lived processes NASIM runs in (CLI, MCP stdio, serverless functions).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, tuple[Any, float]] = {}
        self._clock = time.monotonic  # injectable for tests

    def get(self, key: str) -> Any | None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            value, expires_at = entry
            if expires_at <= self._clock():
                del self._entries[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl_seconds: int) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        with self._lock:
            self._entries[key] = (value, self._clock() + ttl_seconds)

    def delete(self, key: str) -> None:
        with self._lock:
            self._entries.pop(key, None)
