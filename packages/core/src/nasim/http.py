"""Shared HTTP helper for NASIM providers.

Providers never depend on a framework; they use :class:`httpx` through this
module for consistent timeouts, retries with exponential backoff, and a
single place to add structured logging later.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Any

import httpx

from nasim.errors import ProviderDataError, ProviderError

DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_RETRIES = 2
DEFAULT_BACKOFF_SECONDS = 0.5
RETRYABLE_STATUS_CODES: Sequence[int] = (500, 502, 503, 504)


def build_client(timeout: float = DEFAULT_TIMEOUT_SECONDS) -> httpx.Client:
    """Create an ``httpx.Client`` with NASIM defaults (timeout, sane limits)."""
    return httpx.Client(timeout=timeout)


def request_with_retry(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    retries: int = DEFAULT_RETRIES,
    backoff_seconds: float = DEFAULT_BACKOFF_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """Perform an HTTP request with retries on transient failures.

    Retries network/time-out errors and 5xx responses using exponential
    backoff. Raises :class:`~nasim.errors.ProviderError` when all attempts
    fail or a non-retryable HTTP error status is returned.
    """
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = client.request(method, url, params=params, json=json, headers=headers)
            if response.status_code in RETRYABLE_STATUS_CODES and attempt < retries:
                last_error = ProviderError(f"{method} {url} -> HTTP {response.status_code}")
                sleep(backoff_seconds * (2**attempt))
                continue
            response.raise_for_status()
            return response
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_error = exc
            if attempt < retries:
                sleep(backoff_seconds * (2**attempt))
        except httpx.HTTPStatusError as exc:
            # 4xx (bad request, quota, ...) will not improve by retrying.
            raise ProviderError(f"{method} {url} -> HTTP {exc.response.status_code}") from exc
    raise ProviderError(f"{method} {url} failed after {retries + 1} attempts") from last_error


def decode_json_object(response: httpx.Response, source: str) -> dict[str, Any]:
    """Decode a provider body that must be a JSON object.

    Gateways and captive portals sometimes answer 200 with HTML. That is an
    upstream failure (a Persian 502 for users), never an unhandled 500.
    """
    try:
        payload = response.json()
    except ValueError as exc:
        raise ProviderDataError(f"{source}: response is not JSON") from exc
    if not isinstance(payload, dict):
        raise ProviderDataError(f"{source}: expected a JSON object, got {type(payload).__name__}")
    return payload
