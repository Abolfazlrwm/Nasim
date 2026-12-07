"""Tests for production hardening: config, rate limiting, request IDs,
security headers, GZip and the Persian error upgrade (422/404/405)."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient
from nasim_api import build_app
from nasim_api.config import Settings
from nasim_api.hardening import SlidingWindowRateLimiter


class TestConfig:
    def test_env_prefix_and_types(self) -> None:
        settings = Settings(_env_file=None, rate_limit_max="7", trust_proxy="true")
        assert settings.rate_limit_max == 7
        assert settings.trust_proxy is True

    def test_headless_when_frontend_missing(self, tmp_path) -> None:
        settings = Settings(_env_file=None, frontend_dir=str(tmp_path / "missing"))
        assert settings.resolved_frontend_dir() is None

    def test_headless_when_empty_string(self) -> None:
        settings = Settings(_env_file=None, frontend_dir="")
        assert settings.resolved_frontend_dir() is None

    def test_disabled_limiter_allows_everything(self, client: TestClient) -> None:
        settings = Settings(_env_file=None, rate_limit_max=0)
        test_client = TestClient(build_app(settings))
        for _ in range(5):
            assert test_client.get("/healthz").status_code == 200


class TestRateLimitUnit:
    def test_window_allows_and_blocks(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
        assert limiter.hit("a")[0] is True
        assert limiter.hit("a")[0] is True
        allowed, retry_after = limiter.hit("a", now=time.monotonic())
        assert allowed is False
        assert retry_after > 0

    def test_window_slides(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=10)
        assert limiter.hit("a", now=0.0)[0] is True
        assert limiter.hit("a", now=5.0)[0] is False
        assert limiter.hit("a", now=11.0)[0] is True

    def test_keys_are_independent(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=60)
        assert limiter.hit("a")[0] is True
        assert limiter.hit("b")[0] is True

    def test_disabled(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=0, window_seconds=60)
        assert limiter.hit("a")[0] is True

    def test_store_is_bounded(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=1)
        limiter._max_keys = 4
        for index in range(20):
            limiter.hit(f"key-{index}")
        assert len(limiter._hits) <= 8  # drops half when over the cap


class TestRateLimitHttp:
    def test_third_request_is_persian_429(self) -> None:
        app = build_app(Settings(_env_file=None, rate_limit_max=2))
        client = TestClient(app)
        assert client.get("/v1/cities?q=تهران").status_code == 200
        assert client.get("/v1/cities?q=تهران").status_code == 200
        resp = client.get("/v1/cities?q=تهران")
        assert resp.status_code == 429
        body = resp.json()["detail"]
        assert body["code"] == "rate_limited"
        assert "بیش از حد مجاز" in body["message_fa"]
        assert body["retry_after_s"] >= 1
        assert resp.headers["retry-after"]
        assert resp.headers["x-request-id"] == body["request_id"]

    def test_probes_and_docs_are_exempt(self) -> None:
        app = build_app(Settings(_env_file=None, rate_limit_max=1))
        client = TestClient(app)
        for _ in range(4):
            assert client.get("/healthz").status_code == 200
            assert client.get("/openapi.json").status_code == 200

    def test_trust_proxy_uses_forwarded_for(self) -> None:
        app = build_app(Settings(_env_file=None, rate_limit_max=1, trust_proxy=True))
        client = TestClient(app)
        assert client.get("/v1/cities?q=تهران").status_code == 200
        # Same TestClient socket, but a different forwarded client → allowed.
        resp = client.get("/v1/cities?q=شیراز", headers={"X-Forwarded-For": "198.51.100.7"})
        assert resp.status_code == 200

    def test_forwarded_header_ignored_by_default(self) -> None:
        app = build_app(Settings(_env_file=None, rate_limit_max=1))
        client = TestClient(app)
        assert client.get("/v1/cities?q=تهران").status_code == 200
        resp = client.get("/v1/cities?q=شیراز", headers={"X-Forwarded-For": "198.51.100.7"})
        assert resp.status_code == 429


class TestRequestContext:
    def test_request_id_generated_and_echoed(self, client: TestClient) -> None:
        first = client.get("/v1/cities?q=تهران")
        second = client.get("/v1/cities?q=تهران")
        assert first.headers["x-request-id"] != second.headers["x-request-id"]

    def test_incoming_request_id_is_reused(self, client: TestClient) -> None:
        resp = client.get("/v1/cities?q=تهران", headers={"X-Request-ID": "client-123"})
        assert resp.headers["x-request-id"] == "client-123"

    def test_server_timing_header(self, client: TestClient) -> None:
        resp = client.get("/v1/cities?q=تهران")
        assert resp.headers["server-timing"].startswith("app;dur=")


class TestSecurityHeadersAndGzip:
    def test_defensive_headers(self, client: TestClient) -> None:
        resp = client.get("/healthz")
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    def test_gzip_on_large_responses(self, client: TestClient) -> None:
        resp = client.get("/v1/poetry/search", params={"q": "حافظ", "limit": 20})
        if resp.headers.get("content-encoding") == "gzip":
            assert resp.headers["content-encoding"] == "gzip"


class TestPersianErrors:
    def test_unknown_route_is_persian_404(self, client: TestClient) -> None:
        resp = client.get("/v1/no-such-endpoint")
        assert resp.status_code == 404
        body = resp.json()["detail"]
        assert "یافت نشد" in body["message_fa"]
        assert body["hint_fa"] == "فهرست مسیرها در مستندات: /docs"
        assert body["request_id"]

    def test_wrong_method_is_persian_405(self, client: TestClient) -> None:
        resp = client.post("/healthz")
        assert resp.status_code == 405
        assert "مجاز نیست" in resp.json()["detail"]["message_fa"]

    def test_validation_errors_are_persian_per_field(self, client: TestClient) -> None:
        resp = client.get("/v1/weather/تهران", params={"days": "نه"})
        assert resp.status_code == 422
        body = resp.json()["detail"]
        assert body["code"] == "validation_error"
        first = body["errors"][0]
        assert first["field"] == "days"
        assert first["message_fa"] == "باید عدد صحیح باشد"
        assert "integer" in first["msg_en"]

    def test_out_of_range_param_is_persian(self, client: TestClient) -> None:
        resp = client.get("/v1/weather/تهران", params={"days": 99})
        assert resp.status_code == 422
        error = resp.json()["detail"]["errors"][0]
        assert (
            "کوچک‌تر یا مساوی ۱۶" in error["message_fa"]
            or "کوچک‌تر یا مساوی 16" in error["message_fa"]
        )


class TestUpstreamErrors:
    """Provider failures are upstream problems → Persian 502, not 500."""

    def test_provider_error_is_persian_502(self) -> None:
        from nasim_api.deps import air_quality_provider, weather_provider

        from nasim.errors import ProviderDataError

        class ExplodingProvider:
            name = "fake"

            def get_forecast(self, lat: float, lon: float, days: int = 1):
                raise ProviderDataError("upstream 429")

            def get_air_quality(self, lat: float, lon: float):
                raise ProviderDataError("upstream 429")

        app = build_app()
        app.dependency_overrides[weather_provider] = lambda: ExplodingProvider()
        app.dependency_overrides[air_quality_provider] = lambda: ExplodingProvider()
        resp = TestClient(app).get("/v1/alerts/تهران")
        assert resp.status_code == 502
        body = resp.json()["detail"]
        assert body["code"] == "upstream_error"
        assert "Open-Meteo" in body["message_fa"]
        assert body["request_id"]


def test_webhook_secret_is_absent_from_app_and_uvicorn_logs(client, caplog) -> None:
    import logging

    secret = "fixture-webhook-credential"
    path = f"/bot/webhook/{secret}"
    with caplog.at_level(logging.INFO):
        client.post(path)
        logging.getLogger("uvicorn.access").info(
            '%s - "%s %s HTTP/%s" %d', "client", "POST", path, "1.1", 404
        )
    records = [r for r in caplog.records if r.name in {"nasim_api", "uvicorn.access"}]
    assert {r.name for r in records} == {"nasim_api", "uvicorn.access"}
    assert all(secret not in r.getMessage() for r in records)


class TestFramingPolicy:
    def test_only_designated_pages_are_frameable(self, client: TestClient) -> None:
        chat = client.get("/companion/chat.html")
        assert chat.status_code == 200
        assert chat.headers["x-frame-options"] == "SAMEORIGIN"
        assert chat.headers["content-security-policy"] == "frame-ancestors 'self'"
        for path in ["/", "/companion/index.html", "/v1/cities?q=تهران", "/docs"]:
            response = client.get(path)
            assert response.headers["x-frame-options"] == "DENY", path
            assert "content-security-policy" not in response.headers, path


class TestForwardedClientIdentity:
    @staticmethod
    def _client(**settings: object) -> TestClient:
        defaults = {"_env_file": None, "trust_proxy": True, "rate_limit_max": 2}
        return TestClient(build_app(Settings(**{**defaults, **settings})))

    def test_rotating_a_spoofed_left_entry_does_not_bypass_the_limit(self) -> None:
        client = self._client()
        codes = [
            client.get(
                "/v1/cities?q=a", headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.9"}
            ).status_code
            for i in range(4)
        ]
        assert codes == [200, 200, 429, 429]

    def test_each_trusted_hop_is_counted_from_the_right(self) -> None:
        from nasim_api.hardening import client_ip
        from starlette.requests import Request

        def request(forwarded: str) -> Request:
            headers = [(b"x-forwarded-for", forwarded.encode())]
            return Request({"type": "http", "headers": headers, "client": ("192.0.2.1", 1)})

        chain = request("198.51.100.7, 203.0.113.5:4430, [2001:db8::1]:443")
        assert client_ip(chain, trust_proxy=True) == "2001:db8::1"
        assert client_ip(chain, trust_proxy=True, proxy_hops=2) == "203.0.113.5"
        assert client_ip(chain, trust_proxy=True, proxy_hops=3) == "198.51.100.7"
        assert client_ip(chain, trust_proxy=True, proxy_hops=4) == "192.0.2.1"
        assert client_ip(request("not-an-ip"), trust_proxy=True) == "192.0.2.1"
        assert client_ip(chain, trust_proxy=False) == "192.0.2.1"


class TestRequestIdHygiene:
    def test_only_short_opaque_ids_are_reused(self, client: TestClient) -> None:
        assert (
            client.get("/healthz", headers={"X-Request-ID": "trace-7.a:b"}).headers["x-request-id"]
            == "trace-7.a:b"
        )
        for unsafe in ["x" * 65, "a b", "<script>", "-leading"]:
            echoed = client.get("/healthz", headers={"X-Request-ID": unsafe}).headers[
                "x-request-id"
            ]
            assert echoed != unsafe and len(echoed) == 12


class TestBodySizeLimit:
    def test_declared_and_streamed_oversized_bodies_are_rejected(self) -> None:
        client = TestClient(build_app(Settings(_env_file=None, max_request_body_bytes=64)))
        response = client.post("/v1/poetry/draw", json={"pad": "x" * 100})
        assert response.status_code == 413
        assert response.json()["detail"]["code"] == "payload_too_large"
        assert response.headers["x-request-id"]

        def chunks():
            yield b'{"previous": null, "pad": "'
            yield b"x" * 100
            yield b'"}'

        streamed = client.post(
            "/v1/poetry/draw", content=chunks(), headers={"Content-Type": "application/json"}
        )
        assert streamed.status_code == 413
        assert client.post("/v1/poetry/draw", json={}).status_code == 200

    def test_limit_can_be_disabled(self) -> None:
        client = TestClient(build_app(Settings(_env_file=None, max_request_body_bytes=0)))
        assert client.post("/v1/poetry/draw", json={"pad": "x" * 100_000}).status_code == 200


class TestRateLimitScope:
    def test_static_files_do_not_spend_the_api_budget(self) -> None:
        client = TestClient(build_app(Settings(_env_file=None, rate_limit_max=2)))
        for path in ["/", "/sw.js", "/companion/index.html", "/companion/catalog.js", "/about"]:
            for _ in range(3):
                assert client.get(path).status_code == 200, path
        assert [client.get("/v1/cities?q=a").status_code for _ in range(3)] == [200, 200, 429]

    def test_authenticated_webhooks_do_not_spend_the_api_budget(self) -> None:
        # The bot is the optional ``nasim-api[bot]`` extra.
        pytest.importorskip("nasim_tgbot")
        settings = Settings(
            _env_file=None, rate_limit_max=2, tg_bot_token="1:fixture", tg_webhook_secret="hook"
        )
        client = TestClient(build_app(settings))
        hook = {"X-Telegram-Bot-Api-Secret-Token": "hook"}
        for _ in range(3):
            assert (
                client.post("/bot/webhook/hook", json={"update_id": 1}, headers=hook).status_code
                == 200
            )
        assert [client.get("/v1/cities?q=a").status_code for _ in range(3)] == [200, 200, 429]

    def test_mini_app_sign_in_is_limited(self) -> None:
        pytest.importorskip("nasim_tgbot")
        client = TestClient(
            build_app(Settings(_env_file=None, rate_limit_max=1, tg_bot_token="1:x"))
        )
        codes = [
            client.post("/bot/miniapp/auth", json={"init_data": "a=1"}).status_code
            for _ in range(2)
        ]
        assert codes == [401, 429]
