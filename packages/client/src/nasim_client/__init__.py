"""A tiny, dependency-free Python client for the public NASIM HTTP API.

Hand-written against the API's OpenAPI contract (the ``/v1`` endpoints
the PWA itself consumes), standard library only — matching the
project's no-dependency rule. The transport is pluggable so the
contract tests can drive the real FastAPI app in-process, without a
socket; production talks HTTP(S) through urllib.

Every error surfaces as :class:`NasimApiError` carrying the API's
honest Persian ``message_fa`` (and ``hint_fa`` where one exists), plus
the ``request_id`` for correlation with server logs.

Example:
    >>> from nasim_client import NasimClient
    >>> nasim = NasimClient("https://your-nasim-host")
    >>> nasim.weather("تهران")["current"]["temperature"]
"""

from __future__ import annotations

from .client import NasimApiError, NasimClient

__all__ = ["NasimApiError", "NasimClient"]
__version__ = "0.4.1"
