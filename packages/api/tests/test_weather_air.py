"""Endpoint tests: cities, weather and air quality (offline)."""

from __future__ import annotations

from fastapi.testclient import TestClient


class TestCities:
    def test_search_ranks_exact_first(self, client: TestClient) -> None:
        resp = client.get("/v1/cities", params={"q": "تهران", "limit": 3})
        assert resp.status_code == 200
        names = [item["name_fa"] for item in resp.json()]
        assert names[0] == "تهران"
        assert len(names) <= 3

    def test_get_city_with_province(self, client: TestClient) -> None:
        resp = client.get("/v1/cities/آبیک", params={"province": "قزوین"})
        assert resp.status_code == 200
        assert resp.json()["province_fa"] == "قزوین"

    def test_unknown_city_persian_404(self, client: TestClient) -> None:
        resp = client.get("/v1/weather/ناشناخته‌آباد")
        assert resp.status_code == 404
        body = resp.json()["detail"]
        assert body["code"] == "city_not_found"
        assert "پیدا نشد" in body["message_fa"]
        assert "/v1/cities" in body["hint_fa"]

    def test_search_requires_query(self, client: TestClient) -> None:
        assert client.get("/v1/cities").status_code == 422


class TestWeather:
    def test_current_conditions(self, client: TestClient) -> None:
        resp = client.get("/v1/weather/تهران")
        assert resp.status_code == 200
        body = resp.json()
        assert body["current"]["temperature_c"] == 12.0
        assert body["current"]["condition"]["label_fa"]
        assert len(body["daily"]) >= 1

    def test_days_bounds_validated(self, client: TestClient) -> None:
        assert client.get("/v1/weather/تهران", params={"days": 0}).status_code == 422
        assert client.get("/v1/weather/تهران", params={"days": 17}).status_code == 422

    def test_provider_receives_city_coordinates(self, client: TestClient) -> None:
        resp = client.get("/v1/weather/شیراز")
        assert resp.json()["lat"] != 0


class TestAirQuality:
    def test_reading_is_labelled_model_estimate(self, client: TestClient) -> None:
        resp = client.get("/v1/air-quality/تهران")
        assert resp.status_code == 200
        body = resp.json()
        assert body["aqi_us"] == 42
        assert body["category"]["label_fa"] == "خوب"
        assert body["model_estimate"] is True

    def test_advice_for_respiratory_group(self, client: TestClient) -> None:
        resp = client.get("/v1/air-advice/تهران", params={"group": "respiratory"})
        assert resp.status_code == 200
        body = resp.json()
        assert "بیماران تنفسی" in body["advice"]["group"]["label_fa"]
        assert body["advice"]["disclaimer_fa"]

    def test_invalid_group_is_422(self, client: TestClient) -> None:
        resp = client.get("/v1/air-advice/تهران", params={"group": "astronaut"})
        assert resp.status_code == 422
