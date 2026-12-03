"""Shared pytest fixtures: recorded Open-Meteo responses and mock transports."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "open_meteo"


def load_fixture(name: str) -> dict[str, Any]:
    """Load a recorded provider response from tests/fixtures/."""
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def transport_from_fixtures(
    fixtures: list[dict[str, Any] | Exception],
) -> httpx.MockTransport:
    """Build an httpx.MockTransport serving the given payloads in order.

    Each entry is either a JSON-serializable payload (returned with HTTP 200)
    or an Exception instance (raised, for retry/error-path tests).
    """
    queue = list(fixtures)

    def handler(request: httpx.Request) -> httpx.Response:
        if not queue:  # pragma: no cover - guards test authoring mistakes
            raise AssertionError("no more queued responses")
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return httpx.Response(200, json=item)

    return httpx.MockTransport(handler)


@pytest.fixture
def forecast_fixture() -> dict[str, Any]:
    return load_fixture("forecast_tehran.json")


@pytest.fixture
def air_quality_fixture() -> dict[str, Any]:
    return load_fixture("air_quality_tehran.json")


@pytest.fixture
def client_factory() -> Callable[..., httpx.Client]:
    def _make(fixtures: list[dict[str, Any] | Exception]) -> httpx.Client:
        return httpx.Client(transport=transport_from_fixtures(fixtures))

    return _make
