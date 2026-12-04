"""Tests for metadata endpoints, OpenAPI contract and CORS."""

from __future__ import annotations

from fastapi.testclient import TestClient
from nasim_api import build_app


class TestMeta:
    def test_root_card(self, client: TestClient) -> None:
        resp = client.get("/")
        assert resp.status_code == 200
        body = resp.json()
        assert "NASIM API" in body["نام"]
        assert body["مستندات"] == "/docs"
        assert body["مجوز"] == "MIT"

    def test_healthz(self, client: TestClient) -> None:
        resp = client.get("/healthz")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok", "version": "0.6.0"}


class TestOpenApi:
    def test_contract_shape(self, client: TestClient) -> None:
        spec = client.get("/openapi.json").json()
        assert spec["info"]["title"] == "NASIM API"
        assert spec["info"]["version"] == "0.6.0"
        expected = {
            "/v1/cities",
            "/v1/cities/{name}",
            "/v1/weather/{name}",
            "/v1/air-quality/{name}",
            "/v1/air-advice/{name}",
            "/v1/decisions/should-i/{name}",
            "/v1/decisions/what-to-wear/{name}",
            "/v1/decisions/compare",
            "/v1/daily-brief/{name}",
            "/v1/poetry/fal",
            "/v1/poetry/search",
            "/v1/poetry/poem-of-the-day",
            "/v1/poetry/ghazals/{number}",
            "/v1/poetry/weather-poem/{name}",
        }
        assert expected <= set(spec["paths"])
        tag_names = {tag["name"] for tag in spec["tags"]}
        assert tag_names >= {"cities", "poetry", "daily-brief"}


class TestCors:
    def test_default_allows_any_origin(self, client: TestClient) -> None:
        resp = client.get("/healthz", headers={"Origin": "https://pwa.example"})
        assert resp.headers["access-control-allow-origin"] == "*"

    def test_configured_origin_list(self) -> None:
        client = TestClient(build_app(cors_origins=["https://pwa.example"]))
        resp = client.get("/healthz", headers={"Origin": "https://pwa.example"})
        assert resp.headers["access-control-allow-origin"] == "https://pwa.example"

    def test_other_origins_rejected_when_configured(self) -> None:
        client = TestClient(build_app(cors_origins=["https://pwa.example"]))
        resp = client.get("/healthz", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in resp.headers
