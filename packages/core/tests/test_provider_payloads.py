"""Malformed upstream answers are provider errors, and one bad day stays local."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.errors import ProviderDataError
from nasim.weather.open_meteo import OpenMeteoWeatherProvider

FIXTURES = Path(__file__).parent / "fixtures/open_meteo"


def _client(body: bytes) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body)))


@pytest.mark.parametrize("body", [b"<html>gateway</html>", b"[1, 2]", b'"text"'])
def test_non_object_bodies_are_provider_errors(body: bytes) -> None:
    with pytest.raises(ProviderDataError):
        OpenMeteoWeatherProvider(_client(body)).get_forecast(35.7, 51.4)
    with pytest.raises(ProviderDataError):
        OpenMeteoAirQualityProvider(_client(body)).get_air_quality(35.7, 51.4)


def test_non_numeric_aqi_is_a_provider_error() -> None:
    body = json.dumps({"current": {"time": "2026-12-07T10:00", "us_aqi": "n/a"}}).encode()
    with pytest.raises(ProviderDataError):
        OpenMeteoAirQualityProvider(_client(body)).get_air_quality(35.7, 51.4)


def test_a_day_with_missing_required_values_is_dropped_not_invented() -> None:
    payload = json.loads((FIXTURES / "forecast_tehran.json").read_text(encoding="utf-8"))
    total = len(payload["daily"]["time"])
    payload["daily"]["temperature_2m_max"][-1] = None
    payload["daily"]["precipitation_probability_max"][0] = None  # optional field
    forecast = OpenMeteoWeatherProvider(_client(json.dumps(payload).encode())).get_forecast(
        35.7, 51.4, days=total
    )
    assert len(forecast.daily) == total - 1
    assert forecast.daily[0].precipitation_probability_pct is None
    assert str(forecast.daily[-1].date) == payload["daily"]["time"][-2]
