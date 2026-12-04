"""Shared offline provider fakes for API tests (no network, deterministic)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from nasim.aqi import category_for_aqi
from nasim.aqi.models import AirQuality, Pollutant
from nasim.weather.models import (
    CurrentWeather,
    DailyForecast,
    WeatherForecast,
    condition_from_wmo,
)


class FakeWeatherProvider:
    """Returns a fixed synthetic forecast; records calls for assertions."""

    def __init__(
        self,
        *,
        temperature: float = 20.0,
        weather_code: int = 0,
        wind: float = 8.0,
        cloud: float = 10.0,
        precipitation: float = 0.0,
        is_day: bool = True,
    ) -> None:
        self.calls: list[tuple[float, float, int]] = []
        self._forecast = _build_forecast(
            temperature=temperature,
            weather_code=weather_code,
            wind=wind,
            cloud=cloud,
            precipitation=precipitation,
            is_day=is_day,
        )

    name = "fake"

    def get_forecast(self, lat: float, lon: float, days: int = 1) -> WeatherForecast:
        self.calls.append((lat, lon, days))
        return self._forecast


class FakeAirQualityProvider:
    """Returns a fixed synthetic AirQuality reading."""

    def __init__(self, aqi_us: int = 42) -> None:
        self.calls: list[tuple[float, float]] = []
        self._air = AirQuality(
            lat=35.7,
            lon=51.4,
            time=datetime(2026, 12, 3, 10, 30, tzinfo=UTC),
            aqi_us=aqi_us,
            category=category_for_aqi(aqi_us),
            dominant_pollutant=Pollutant.PM2_5,
            pollutants_ug_m3={Pollutant.PM2_5: 12.0, Pollutant.PM10: 25.0},
            provider="fake",
            model_estimate=True,
        )

    name = "fake"

    def get_air_quality(self, lat: float, lon: float) -> AirQuality:
        self.calls.append((lat, lon))
        return self._air


def _build_forecast(**kwargs: Any) -> WeatherForecast:
    current = CurrentWeather(
        time="2026-12-03T14:00",
        temperature_c=kwargs["temperature"],
        apparent_temperature_c=kwargs["temperature"] - 2,
        humidity_pct=40.0,
        wind_kmh=kwargs["wind"],
        wind_direction_deg=270,
        cloud_cover_pct=kwargs["cloud"],
        precipitation_mm=kwargs["precipitation"],
        weather_code=kwargs["weather_code"],
        condition=condition_from_wmo(kwargs["weather_code"]),
        is_day=kwargs["is_day"],
    )
    daily = DailyForecast(
        date="2026-12-03",
        weather_code=kwargs["weather_code"],
        condition=condition_from_wmo(kwargs["weather_code"]),
        temperature_max_c=kwargs["temperature"] + 3,
        temperature_min_c=kwargs["temperature"] - 6,
        precipitation_sum_mm=kwargs["precipitation"],
        precipitation_probability_pct=10.0,
        wind_max_kmh=kwargs["wind"] + 5,
        sunrise=None,
        sunset=None,
        uv_index_max=4.0,
    )
    return WeatherForecast(
        lat=35.7,
        lon=51.4,
        timezone="Asia/Tehran",
        current=current,
        daily=[daily],
        provider="fake",
        fetched_at="2026-12-03T10:30:00Z",  # type: ignore[arg-type]
    )


class MappingWeatherProvider:
    """Per-coordinate synthetic forecasts (for two-city comparisons)."""

    name = "fake-mapped"

    def __init__(self, conditions: dict[tuple[float, float], dict[str, Any]]) -> None:
        self._conditions = conditions

    def get_forecast(self, lat: float, lon: float, days: int = 1) -> WeatherForecast:
        spec = self._conditions[(lat, lon)]
        return _build_forecast(
            temperature=spec.get("temperature", 20.0),
            weather_code=spec.get("weather_code", 0),
            wind=spec.get("wind", 8.0),
            cloud=spec.get("cloud", 10.0),
            precipitation=spec.get("precipitation", 0.0),
            is_day=True,
        )


class MappingAirQualityProvider:
    """Per-coordinate synthetic AQI readings."""

    name = "fake-mapped"

    def __init__(self, aqi_by_city: dict[tuple[float, float], int]) -> None:
        self._aqi = aqi_by_city

    def get_air_quality(self, lat: float, lon: float) -> AirQuality:
        aqi_us = self._aqi[(lat, lon)]
        return AirQuality(
            lat=lat,
            lon=lon,
            time=datetime(2026, 12, 4, 10, 30, tzinfo=UTC),
            aqi_us=aqi_us,
            category=category_for_aqi(aqi_us),
            dominant_pollutant=Pollutant.PM2_5,
            pollutants_ug_m3={Pollutant.PM2_5: 12.0, Pollutant.PM10: 25.0},
            provider="fake",
            model_estimate=True,
        )
