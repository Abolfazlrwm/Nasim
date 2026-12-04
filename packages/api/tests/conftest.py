"""Shared TestClient fixture: the app with offline provider fakes."""

from __future__ import annotations

import pytest
from api_fakes import MappingAirQualityProvider, MappingWeatherProvider
from fastapi.testclient import TestClient
from nasim_api import build_app
from nasim_api.deps import air_quality_provider, city_repository, weather_provider


@pytest.fixture
def client() -> TestClient:
    """The real app with weather/AQI providers replaced by offline fakes."""
    app = build_app()
    repo = city_repository()
    tehran = repo.get_by_name("تهران")
    shiraz = repo.get_by_name("شیراز")
    app.dependency_overrides[weather_provider] = lambda: MappingWeatherProvider(
        {
            (tehran.lat, tehran.lon): {"temperature": 12.0, "weather_code": 0, "wind": 8.0},
            (shiraz.lat, shiraz.lon): {
                "temperature": 20.0,
                "weather_code": 65,
                "wind": 45.0,
                "precipitation": 4.0,
            },
        }
    )
    app.dependency_overrides[air_quality_provider] = lambda: MappingAirQualityProvider(
        {(tehran.lat, tehran.lon): 42, (shiraz.lat, shiraz.lon): 150}
    )
    return TestClient(app)
