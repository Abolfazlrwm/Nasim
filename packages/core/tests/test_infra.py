"""Tests for cache, http retry helper and error types."""

from __future__ import annotations

import threading

import httpx
import pytest

from nasim.cache import InMemoryCache
from nasim.errors import CityNotFoundError, NasimError, ProviderDataError, ProviderError
from nasim.http import request_with_retry


class TestInMemoryCache:
    def test_set_get_roundtrip(self) -> None:
        cache = InMemoryCache()
        cache.set("k", {"a": 1}, ttl_seconds=60)
        assert cache.get("k") == {"a": 1}

    def test_missing_key_returns_none(self) -> None:
        assert InMemoryCache().get("nope") is None

    def test_expiry(self, monkeypatch: pytest.MonkeyPatch) -> None:
        cache = InMemoryCache()
        now = 1000.0
        monkeypatch.setattr(cache, "_clock", lambda: now)
        cache.set("k", "v", ttl_seconds=10)
        now = 1009.9
        assert cache.get("k") == "v"
        now = 1010.1
        assert cache.get("k") is None

    def test_delete(self) -> None:
        cache = InMemoryCache()
        cache.set("k", "v", ttl_seconds=60)
        cache.delete("k")
        assert cache.get("k") is None
        cache.delete("k")  # deleting a missing key is a no-op

    def test_invalid_ttl_rejected(self) -> None:
        with pytest.raises(ValueError, match="ttl"):
            InMemoryCache().set("k", "v", ttl_seconds=0)

    def test_thread_safety_smoke(self) -> None:
        cache = InMemoryCache()

        def writer(index: int) -> None:
            for i in range(200):
                cache.set(f"k{index}-{i}", i, ttl_seconds=60)
                cache.get(f"k{index - 1 if index else 0}-{i}")

        threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert cache.get("k3-199") == 199


class TestRequestWithRetry:
    def test_retries_on_503_then_succeeds(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("time.sleep", lambda _s: None)
        calls: list[int] = []

        def handler(_request: httpx.Request) -> httpx.Response:
            calls.append(1)
            if len(calls) == 1:
                return httpx.Response(503)
            return httpx.Response(200, json={"ok": True})

        client = httpx.Client(transport=httpx.MockTransport(handler))
        response = request_with_retry(client, "GET", "https://example.test/api", retries=2)
        assert response.json() == {"ok": True}
        assert len(calls) == 2

    def test_gives_up_after_retries(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("time.sleep", lambda _s: None)
        client = httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(500)))
        with pytest.raises(ProviderError):
            request_with_retry(client, "GET", "https://example.test/api", retries=1)

    def test_4xx_not_retried(self) -> None:
        calls: list[int] = []

        def handler(_request: httpx.Request) -> httpx.Response:
            calls.append(1)
            return httpx.Response(429)

        client = httpx.Client(transport=httpx.MockTransport(handler))
        with pytest.raises(ProviderError):
            request_with_retry(client, "GET", "https://example.test/api")
        assert len(calls) == 1

    def test_timeout_retried(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("time.sleep", lambda _s: None)

        def handler(_request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectTimeout("boom")

        client = httpx.Client(transport=httpx.MockTransport(handler))
        with pytest.raises(ProviderError):
            request_with_retry(client, "GET", "https://example.test/api", retries=1)


class TestErrors:
    def test_user_messages_are_persian(self) -> None:
        assert "شهر" in CityNotFoundError().user_message_fa
        assert "سرویس" in ProviderError().user_message_fa
        assert "پاسخ" in ProviderDataError().user_message_fa

    def test_custom_message_and_typed_message(self) -> None:
        error = NasimError("technical detail")
        assert str(error) == "technical detail"
        assert "متأسفانه" in error.user_message_fa

    def test_hierarchy(self) -> None:
        assert issubclass(ProviderDataError, ProviderError)
        assert issubclass(ProviderError, NasimError)
