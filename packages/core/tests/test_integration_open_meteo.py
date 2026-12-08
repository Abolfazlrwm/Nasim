"""Live-service integration checks — opt-in only, never run in CI.

Run manually with::

    pytest -m integration

These tests call the real Open-Meteo API and are skipped by default
(`addopts = -m 'not integration'`). They verify that recorded fixtures and
parsing logic still match the live API (the forecast fixture was built from
the official OpenAPI spec; see docs/data-sources.md for the quota story).
"""

from __future__ import annotations

import httpx
import pytest

from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.http import DEFAULT_TIMEOUT_SECONDS
from nasim.weather.open_meteo import OpenMeteoWeatherProvider

TEHRAN = (35.6892, 51.389)


@pytest.mark.integration
def test_live_weather_forecast() -> None:
    with httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
        provider = OpenMeteoWeatherProvider(client)
        forecast = provider.get_forecast(*TEHRAN, days=2)
    assert forecast.provider == "open-meteo"
    assert forecast.daily
    assert forecast.timezone == "Asia/Tehran"


@pytest.mark.integration
def test_live_air_quality() -> None:
    with httpx.Client(timeout=DEFAULT_TIMEOUT_SECONDS) as client:
        provider = OpenMeteoAirQualityProvider(client)
        air = provider.get_air_quality(*TEHRAN)
    assert air.provider == "open-meteo"
    assert air.aqi_us is not None and air.aqi_us >= 0
