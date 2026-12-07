"""A missing AQI reading is reported as missing; it never takes weather down."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from api_fakes import FakeWeatherProvider
from fastapi.testclient import TestClient
from nasim_api.deps import air_quality_provider, weather_provider
from nasim_api.main import build_app

from nasim.aqi.models import AirQuality
from nasim.errors import ProviderError


class _NoReading:
    name = "fixture"

    def get_air_quality(self, lat: float, lon: float) -> AirQuality:
        return AirQuality(
            lat=lat, lon=lon, time=datetime(2026, 1, 1, tzinfo=UTC), provider="fixture"
        )


class _Down:
    name = "fixture"

    def get_air_quality(self, lat: float, lon: float) -> AirQuality:
        raise ProviderError("air-quality upstream unavailable")


@pytest.fixture(params=[_NoReading, _Down], ids=["no-reading", "provider-down"])
def client(request) -> TestClient:
    app = build_app()
    app.dependency_overrides[weather_provider] = lambda: FakeWeatherProvider()
    app.dependency_overrides[air_quality_provider] = lambda: request.param()
    return TestClient(app)


def test_brief_keeps_weather_and_decisions_without_inventing_aqi(client: TestClient) -> None:
    response = client.get("/v1/daily-brief/تهران", params={"include_text": "true"})
    assert response.status_code == 200
    body = response.json()
    assert body["brief"]["advice"] is None
    assert body["brief"]["current"]["temperature_c"] == 20.0
    assert body["brief"]["recommendations"]
    assert "در دسترس نیست" in body["text_fa"]
    assert "شاخص ۰" not in body["text_fa"] and "پاک" not in body["text_fa"]


def test_comparison_reports_an_unknown_difference(client: TestClient) -> None:
    response = client.get("/v1/decisions/compare", params={"a": "تهران", "b": "شیراز"})
    assert response.status_code == 200
    body = response.json()
    assert body["aqi_delta"] is None
    assert body["better_city_fa"]


def test_air_advice_is_an_honest_answer_not_a_server_error() -> None:
    app = build_app()
    app.dependency_overrides[air_quality_provider] = lambda: _NoReading()
    response = TestClient(app).get("/v1/air-advice/تهران", params={"group": "heart"})
    assert response.status_code == 200
    body = response.json()
    assert body["advice"] is None and body["air_quality"]["aqi_us"] is None
    assert "در دسترس نیست" in body["note_fa"]
