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

import asyncio
import ipaddress
import json
import logging
import re
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, ClassVar

from starlette.requests import Request
from starlette.responses import Response

if TYPE_CHECKING:
    import sqlite3

    from fastapi import FastAPI
    from starlette.types import ASGIApp, Message, Receive, Scope, Send

_logger = logging.getLogger("nasim_api")

# Paths that never count against the rate limit and are never logged as
# request lines: probes and the static PWA shell.
_EXEMPT_PATHS = ("/healthz", "/docs", "/redoc", "/openapi.json", "/assets/")

_PROD = "prod"


class SlidingWindowRateLimiter:
    """Per-key sliding-window limiter with bounded memory."""

    # Pure in-memory bookkeeping: cheap enough to run on the event loop.
    blocks_on_io: ClassVar[bool] = False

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

    # A transaction can wait up to busy_timeout for other workers' locks.
    blocks_on_io: ClassVar[bool] = True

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


def _parse_ip(value: str) -> str | None:
    """Normalize one forwarded hop; ports and IPv6 brackets are not identity."""
    candidate = value.strip()
    if candidate.startswith("[") and "]" in candidate:
        candidate = candidate[1 : candidate.index("]")]
    elif candidate.count(":") == 1 and "." in candidate:
        candidate = candidate.split(":", 1)[0]
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def client_ip(request: Request, *, trust_proxy: bool, proxy_hops: int = 1) -> str:
    """The rate-limit and quota key.

    The left side of ``X-Forwarded-For`` is supplied by the client. Each
    trusted reverse proxy appends the address it received a request from,
    so with ``proxy_hops`` trusted proxies, the client is the entry at that
    position from the right. An absent, short or malformed chain falls back
    to the socket peer instead of trusting a forged address.
    """
    peer = request.client.host if request.client else "unknown"
    if not trust_proxy:
        return peer
    chain = request.headers.get("X-Forwarded-For", "").split(",")
    if proxy_hops < 1 or len(chain) < proxy_hops:
        return peer
    return _parse_ip(chain[-proxy_hops]) or peer


def request_identity(request: Request) -> str:
    """The configured client identity of a request."""
    settings = request.app.state.settings
    return client_ip(
        request,
        trust_proxy=settings.trust_proxy,
        proxy_hops=getattr(settings, "trusted_proxy_hops", 1),
    )


_REQUEST_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,63}")


def safe_request_id(value: str | None) -> str:
    """Reuse a short opaque correlation id; otherwise generate a fresh one."""
    if value and _REQUEST_ID.fullmatch(value):
        return value
    return uuid.uuid4().hex[:12]


def is_exempt(path: str) -> bool:
    """Probes, docs and static assets bypass the limiter and log line."""
    return path.startswith(_EXEMPT_PATHS)


# Only computed or upstream-backed endpoints spend the per-client budget.
# Static files are cheap and one page load requests about ten of them, so
# counting them locked out users sharing a carrier-grade NAT address. The
# Telegram webhook is authenticated by its secret and carries the bot's
# whole traffic from a few Telegram addresses.
_LIMITED_PREFIXES = ("/v1/", "/bot/miniapp/auth")


def is_limiter_exempt(path: str) -> bool:
    """True for everything except the API and the Mini App sign-in.

    Exempt paths still get their request log line (except probes, docs and
    static assets, see :func:`is_exempt`); the operator dashboard is audited.
    """
    return not path.startswith(_LIMITED_PREFIXES)


def request_context(
    app: FastAPI,
    settings: Any,
    limiter: SlidingWindowRateLimiter,
) -> None:
    """Install the request-ID + logging + rate-limit middleware."""

    @app.middleware("http")
    async def context_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        path = request.url.path
        request_id = safe_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = request_id
        started = time.perf_counter()

        if not is_limiter_exempt(path) and limiter.max_requests > 0:
            identity = request_identity(request)
            if limiter.blocks_on_io:
                # Never let a shared-store lock wait freeze every other request.
                allowed, retry_after = await asyncio.to_thread(limiter.hit, identity)
            else:
                allowed, retry_after = limiter.hit(identity)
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


# Pages intentionally rendered inside a frame. Everything else stays DENY.
# The companion chat is an iframe of the companion itself; Telegram Web
# renders a Mini App in an iframe on web.telegram.org.
_FRAME_ANCESTORS = {
    "/companion/chat.html": "'self'",
    "/bot/miniapp": "'self' https://web.telegram.org",
}


def install_security_headers(app: FastAPI) -> None:
    """Static defensive headers on every response."""

    @app.middleware("http")
    async def headers_middleware(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        ancestors = _FRAME_ANCESTORS.get(request.url.path)
        if ancestors is None:
            response.headers.setdefault("X-Frame-Options", "DENY")
        else:
            # frame-ancestors is the modern control; X-Frame-Options cannot
            # list a second origin, so it is only kept for same-origin frames.
            response.headers.setdefault("Content-Security-Policy", f"frame-ancestors {ancestors}")
            if ancestors == "'self'":
                response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response


class BodySizeLimitMiddleware:
    """Reject oversized request bodies before route parsing.

    Pure ASGI, so it works before FastAPI buffers or decodes JSON. Bodies
    are read at most once up to the limit and replayed to the application;
    later ``receive`` calls (disconnect detection for streams) pass through.
    """

    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or self.max_bytes <= 0:
            await self.app(scope, receive, send)
            return
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None:
            try:
                too_large = int(declared) > self.max_bytes
            except ValueError:
                too_large = True
            if too_large:
                await _payload_too_large(send)
                return
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body = message.get("body", b"")
            size += len(body)
            if size > self.max_bytes:
                await _payload_too_large(send)
                return
            chunks.append(body)
            if not message.get("more_body", False):
                break
        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": b"".join(chunks), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


async def _payload_too_large(send: Send) -> None:
    body = json.dumps(
        {
            "detail": {
                "code": "payload_too_large",
                "message_fa": "حجم درخواست بیش از حد مجاز است.",
            }
        },
        ensure_ascii=False,
    ).encode()
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
