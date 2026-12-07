"""Production hardening: rate limiting, request IDs, structured logs.

Three independent pieces, all dependency-free:

- :class:`SlidingWindowRateLimiter` — in-memory, per-client, with
  ``Retry-After`` reporting. Sized buckets are pruned on hit so the
  store cannot grow without bound.
- :func:`request_context` — a ``X-Request-ID`` middleware that also
  emits one structured log line per request (JSON in prod, human in
  dev). The request id is echoed in every error body for correlation.
- :func:`install_security_headers` — small static headers on every
  response.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from starlette.requests import Request
from starlette.responses import Response

if TYPE_CHECKING:
    import sqlite3

_logger = logging.getLogger("nasim_api")

# Paths that never count against the rate limit and are never logged as
# request lines: probes and the static PWA shell.
_EXEMPT_PATHS = ("/healthz", "/docs", "/redoc", "/openapi.json", "/assets/")

_PROD = "prod"


class SlidingWindowRateLimiter:
    """Per-key sliding-window limiter with bounded memory."""

    def __init__(self, max_requests: int, window_seconds: float) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        # Hard cap so an attacker cannot grow the store with fake keys.
        self._max_keys = 10_000

    def touch_worker(self, now: float | None = None) -> None:
        """In-memory limiter cannot see other processes — unknown."""
        return None

    def live_workers(self, now: float | None = None) -> int | None:
        """In-memory limiter cannot see other processes — unknown."""
        return None

    def hit(self, key: str, now: float | None = None) -> tuple[bool, float]:
        """Record one hit; return ``(allowed, retry_after_seconds)``."""
        if self.max_requests <= 0:
            return True, 0.0
        moment = time.monotonic() if now is None else now
        bucket = self._hits[key]
        self._prune(bucket, moment)
        if len(bucket) >= self.max_requests:
            retry_after = max(0.0, self.window_seconds - (moment - bucket[0]))
            return False, retry_after
        bucket.append(moment)
        if len(self._hits) > self._max_keys:
            self._drop_oldest_keys()
        return True, 0.0

    def snapshot(self, now: float | None = None) -> dict[str, int]:
        """Read-only per-key hit counts inside the current window.

        The dashboard's raw material (v1.5.0) — pruning first so stale
        keys never show up. Keys are masked by the caller before display.
        """
        moment = time.monotonic() if now is None else now
        counts: dict[str, int] = {}
        for key, bucket in self._hits.items():
            self._prune(bucket, moment)
            if bucket:
                counts[key] = len(bucket)
        return counts

    def _prune(self, bucket: deque[float], now: float) -> None:
        horizon = now - self.window_seconds
        while bucket and bucket[0] <= horizon:
            bucket.popleft()

    def _drop_oldest_keys(self) -> None:
        oldest = sorted(self._hits.items(), key=lambda kv: kv[1][0] if kv[1] else 0.0)
        for key, _ in oldest[: len(oldest) // 2]:
            del self._hits[key]


class SqliteSlidingWindowRateLimiter(SlidingWindowRateLimiter):
    """The same sliding window, one SQLite file: shared across workers.

    ``uvicorn --workers 4`` quietly multiplies the in-process limit —
    each worker would allow 120/min for a real 480/min. This store
    keeps the window in a single SQLite file (WAL) so workers share
    one counter, with ``BEGIN IMMEDIATE`` serializing the
    count-then-insert race. Wall-clock time (``time.time()``) instead
    of ``time.monotonic()`` — monotonic epochs differ per process, and
    a shared file needs one clock (ADR 0020). Single-host only;
    multi-host needs Redis and is explicitly not supported.
    """

    def __init__(self, max_requests: int, window_seconds: float, *, path: str) -> None:
        import sqlite3
        from pathlib import Path

        super().__init__(max_requests, window_seconds)
        self._path = path
        parent = Path(path).expanduser().parent
        if str(parent):
            parent.mkdir(parents=True, exist_ok=True)
        self._worker_id = uuid.uuid4().hex[:12]  # per-instance heartbeat key
        conn = sqlite3.connect(path, timeout=10, isolation_level=None)
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("CREATE TABLE IF NOT EXISTS hits (key TEXT NOT NULL, ts REAL NOT NULL)")
            conn.execute("CREATE INDEX IF NOT EXISTS hits_ts ON hits (ts)")
            conn.execute("CREATE INDEX IF NOT EXISTS hits_key_ts ON hits (key, ts)")
            # worker heartbeat (v1.7.0): pids seen recently in this file
            conn.execute(
                "CREATE TABLE IF NOT EXISTS state_meta"
                " (key TEXT PRIMARY KEY, last_seen REAL NOT NULL)"
            )
        finally:
            conn.close()

    def _open(self) -> sqlite3.Connection:
        import sqlite3

        conn = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def hit(self, key: str, now: float | None = None) -> tuple[bool, float]:
        """Atomic count-then-insert: budget can never be overspent."""
        if self.max_requests <= 0:
            return True, 0.0
        # wall clock: a shared file must use one clock across processes
        moment = time.time() if now is None else now
        conn = self._open()
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM hits WHERE ts <= ?", (moment - self.window_seconds,))
            used = conn.execute("SELECT COUNT(*) FROM hits WHERE key = ?", (key,)).fetchone()[0]
            if used >= self.max_requests:
                oldest = conn.execute("SELECT MIN(ts) FROM hits WHERE key = ?", (key,)).fetchone()[
                    0
                ]
                retry_after = max(0.0, self.window_seconds - (moment - oldest))
                conn.execute("COMMIT")
                return False, retry_after
            conn.execute("INSERT INTO hits (key, ts) VALUES (?, ?)", (key, moment))
            self._touch(conn, moment)
            conn.execute("COMMIT")
            return True, 0.0
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def _touch(self, conn: Any, moment: float) -> None:
        """Heartbeat this instance into the shared file (piggyback, same tx).

        One heartbeat id per limiter instance — each uvicorn worker
        builds the limiter once at startup, so instance ≈ process.
        Stale ids expire with the 60 s window; nothing grows.
        """
        conn.execute(
            "INSERT INTO state_meta (key, last_seen) VALUES (?, ?)"
            " ON CONFLICT (key) DO UPDATE SET last_seen = excluded.last_seen",
            (f"worker:{self._worker_id}", moment),
        )

    def touch_worker(self, now: float | None = None) -> None:
        """Explicit heartbeat (stats calls with no limiter hit to piggyback)."""
        moment = time.time() if now is None else now
        conn = self._open()
        try:
            conn.execute("BEGIN IMMEDIATE")
            self._touch(conn, moment)
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def live_workers(self, now: float | None = None) -> int | None:
        """Distinct pids heartbeating within the last 60 seconds."""
        moment = time.time() if now is None else now
        conn = self._open()
        try:
            count = conn.execute(
                "SELECT COUNT(*) FROM state_meta WHERE key LIKE 'worker:%' AND last_seen > ?",
                (moment - 60,),
            ).fetchone()[0]
        finally:
            conn.close()
        return int(count)

    def snapshot(self, now: float | None = None) -> dict[str, int]:
        """Read-only per-key counts inside the window (dashboard)."""
        moment = time.time() if now is None else now
        conn = self._open()
        try:
            rows = conn.execute(
                "SELECT key, COUNT(*) FROM hits WHERE ts > ? GROUP BY key",
                (moment - self.window_seconds,),
            ).fetchall()
        finally:
            conn.close()
        return {key: int(count) for key, count in rows}


def build_limiter(settings: Any) -> SlidingWindowRateLimiter:
    """Pick the limiter store from settings (ADR 0020).

    ``NASIM_SHARED_STATE_DB`` set ⇒ the SQLite-backed limiter shared
    across this host's workers; unset ⇒ the default in-process store
    (unchanged behavior, zero new I/O).
    """
    path = getattr(settings, "shared_state_db", None)
    if path:
        return SqliteSlidingWindowRateLimiter(
            settings.rate_limit_max, settings.rate_limit_window_s, path=path
        )
    return SlidingWindowRateLimiter(settings.rate_limit_max, settings.rate_limit_window_s)


def mask_identity(key: str) -> str:
    """Mask a rate-limit/quota identity for display (v1.5.0 dashboard).

    IPv4 keeps its first two octets, IPv6 its first two groups, anything
    else its first six characters — enough to correlate log lines,
    little enough that a full client address never leaves the process.
    """
    parts = key.split(".")
    if len(parts) == 4 and all(part.isdigit() for part in parts):
        return f"{parts[0]}.{parts[1]}.••.••"
    if ":" in key:
        groups = [group for group in key.split(":") if group]
        return f"{groups[0]}:{groups[1]}::••" if len(groups) >= 2 else "••"
    return key[:6] + "…" if len(key) > 6 else key


def client_ip(request: Request, *, trust_proxy: bool) -> str:
    """The rate-limit key: the client IP, or the first proxy hop if trusted."""
    if trust_proxy:
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def is_exempt(path: str) -> bool:
    """Probes, docs and static assets bypass the limiter and log line."""
    return path.startswith(_EXEMPT_PATHS)


def is_limiter_exempt(path: str) -> bool:
    """Exempt from the limiter only: adds the operator's /internal/*.

    Unlike :func:`is_exempt` these paths still get their request log
    line — the operator wants the dashboard itself audited too.
    """
    return is_exempt(path) or path.startswith("/internal/")


def request_context(
    app: Any,
    settings: Any,
    limiter: SlidingWindowRateLimiter,
) -> None:
    """Install the request-ID + logging + rate-limit middleware."""

    @app.middleware("http")
    async def context_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        started = time.perf_counter()

        if not is_limiter_exempt(path) and limiter.max_requests > 0:
            allowed, retry_after = limiter.hit(client_ip(request, trust_proxy=settings.trust_proxy))
            if not allowed:
                _log_request(request, request_id, 429, time.perf_counter() - started)
                return _rate_limited_response(request_id, retry_after)

        try:
            response = await call_next(request)
        except Exception:
            _log_request(request, request_id, 500, time.perf_counter() - started)
            raise
        duration_ms = (time.perf_counter() - started) * 1000
        _log_request(request, request_id, response.status_code, duration_ms / 1000)
        response.headers["X-Request-ID"] = request_id
        if not is_exempt(path):
            response.headers["Server-Timing"] = f"app;dur={duration_ms:.1f}"
        return response


def _rate_limited_response(request_id: str, retry_after: float) -> Response:
    seconds = max(1, round(retry_after))
    return Response(
        status_code=429,
        headers={"Retry-After": str(seconds), "X-Request-ID": request_id},
        content=json.dumps(
            {
                "detail": {
                    "code": "rate_limited",
                    "message_fa": "تعداد درخواست‌ها بیش از حد مجاز است؛ کمی صبر کنید.",
                    "retry_after_s": seconds,
                    "request_id": request_id,
                }
            },
            ensure_ascii=False,
        ),
        media_type="application/json",
    )


def log_path(path: str) -> str:
    """Do not persist credentials carried by Telegram webhook paths."""
    return "/bot/webhook/[redacted]" if path.startswith("/bot/webhook/") else path


class WebhookAccessFilter(logging.Filter):
    """Uvicorn logs the raw request target independently of our middleware."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            record.args = (*args[:2], log_path(args[2]), *args[3:])
        return True


WEBHOOK_ACCESS_FILTER = WebhookAccessFilter()


def _log_request(request: Request, request_id: str, status: int, seconds: float) -> None:
    if request.app.state.environment == _PROD:
        _logger.info(
            json.dumps(
                {
                    "event": "request",
                    "method": request.method,
                    "path": log_path(request.url.path),
                    "status": status,
                    "duration_ms": round(seconds * 1000, 1),
                    "request_id": request_id,
                },
                ensure_ascii=False,
            )
        )
    else:
        _logger.info(
            "%s %s -> %s (%.1f ms) [%s]",
            request.method,
            log_path(request.url.path),
            status,
            seconds * 1000,
            request_id,
        )


def install_security_headers(app: Any) -> None:
    """Static defensive headers on every response."""

    @app.middleware("http")
    async def headers_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response
