"""Endpoint tests: poetry (fal, search, potd, ghazals, weather matching)."""

from __future__ import annotations

from fastapi.testclient import TestClient


class TestPoetry:
    def test_fal_is_deterministic_per_seed_and_day(self, client: TestClient) -> None:
        first = client.get("/v1/poetry/fal", params={"seed": "مریم", "day": "2026-12-04"}).json()
        second = client.get("/v1/poetry/fal", params={"seed": "مریم", "day": "2026-12-04"}).json()
        assert first["poem"]["id"] == second["poem"]["id"] >= 1
        assert first["interpretation_fa"]
        assert first["closing_fa"]

    def test_search_finds_matla(self, client: TestClient) -> None:
        resp = client.get("/v1/poetry/search", params={"q": "الا یا ایها الساقی", "limit": 3})
        assert resp.status_code == 200
        hits = resp.json()
        assert len(hits) >= 1
        assert hits[0]["hemistich"]
        assert hits[0]["poem"]["id"] >= 1

    def test_search_requires_min_length(self, client: TestClient) -> None:
        assert client.get("/v1/poetry/search", params={"q": "ا"}).status_code == 422

    def test_poem_of_the_day_pinned(self, client: TestClient) -> None:
        resp = client.get("/v1/poetry/poem-of-the-day", params={"day": "2026-12-04"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["date_fa"] == "۱۳ آذر ۱۴۰۵"
        assert body["matla_fa"]

    def test_ghazal_by_number(self, client: TestClient) -> None:
        resp = client.get("/v1/poetry/ghazals/1")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == 1
        assert body["couplets"]

    def test_ghazal_out_of_range_is_404(self, client: TestClient) -> None:
        resp = client.get("/v1/poetry/ghazals/99999")
        assert resp.status_code == 404
        body = resp.json()["detail"]
        assert "دیتاست نیست" in body["message_fa"]

    def test_weather_poem_matches_condition(self, client: TestClient) -> None:
        resp = client.get("/v1/poetry/weather-poem/تهران")
        assert resp.status_code == 200
        body = resp.json()
        assert body["weather_signal"]
        assert body["reason_fa"]
        assert body["matla_fa"]
