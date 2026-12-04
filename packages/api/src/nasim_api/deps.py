"""Shared dependencies: repositories and providers for the API layer.

Singletons are created lazily on first use and replaced in tests with
FastAPI's ``dependency_overrides`` — the same provider-injection idea as
the core library and the MCP server.
"""

from __future__ import annotations

from nasim.aqi import AirQualityProvider
from nasim.cities.repository import CityRepository
from nasim.poetry import PoetryRepository
from nasim.weather.base import WeatherProvider

_city_repository: CityRepository | None = None
_poetry_repository: PoetryRepository | None = None
_weather_provider: WeatherProvider | None = None
_air_quality_provider: AirQualityProvider | None = None


def city_repository() -> CityRepository:
    """The bundled 211-city repository (offline, validated at load)."""
    global _city_repository
    if _city_repository is None:
        from nasim.cities import get_default_repository

        _city_repository = get_default_repository()
    return _city_repository


def poetry_repository() -> PoetryRepository:
    """The bundled Hafez dataset (495 ghazals, offline)."""
    global _poetry_repository
    if _poetry_repository is None:
        from nasim.poetry import PoetryRepository

        _poetry_repository = PoetryRepository.from_package_data()
    return _poetry_repository


def weather_provider() -> WeatherProvider:
    """The Open-Meteo weather provider (TTL-cached, key-less)."""
    global _weather_provider
    if _weather_provider is None:
        from nasim.weather.open_meteo import OpenMeteoWeatherProvider

        _weather_provider = OpenMeteoWeatherProvider()
    return _weather_provider


def air_quality_provider() -> AirQualityProvider:
    """The Open-Meteo air-quality provider (US-EPA scale)."""
    global _air_quality_provider
    if _air_quality_provider is None:
        from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider

        _air_quality_provider = OpenMeteoAirQualityProvider()
    return _air_quality_provider
