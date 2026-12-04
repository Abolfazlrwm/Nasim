"""Process-wide singletons for the MCP server (lazy, test-overridable).

Repositories load once (bundled datasets); the weather/AQI providers are
created lazily with their built-in TTL caches. Tests replace the
providers via :func:`use_weather_provider` before calling tools.
"""

from __future__ import annotations

from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.cities.repository import CityRepository
from nasim.poetry import PoetryRepository
from nasim.weather.base import WeatherProvider
from nasim.weather.open_meteo import OpenMeteoWeatherProvider

_city_repository: CityRepository | None = None
_poetry_repository: PoetryRepository | None = None
_weather_provider: WeatherProvider | None = None
_air_quality_provider: OpenMeteoAirQualityProvider | None = None


def city_repository() -> CityRepository:
    """The bundled Iranian-city repository (loaded once)."""
    global _city_repository
    if _city_repository is None:
        _city_repository = CityRepository.from_package_data()
    return _city_repository


def poetry_repository() -> PoetryRepository:
    """The bundled Hafez repository (loaded once)."""
    global _poetry_repository
    if _poetry_repository is None:
        _poetry_repository = PoetryRepository.from_package_data()
    return _poetry_repository


def weather_provider() -> WeatherProvider:
    """The live weather provider (Open-Meteo, TTL-cached)."""
    global _weather_provider
    if _weather_provider is None:
        _weather_provider = OpenMeteoWeatherProvider(ttl_seconds=600)
    return _weather_provider


def air_quality_provider() -> OpenMeteoAirQualityProvider:
    """The live air-quality provider (Open-Meteo, TTL-cached)."""
    global _air_quality_provider
    if _air_quality_provider is None:
        _air_quality_provider = OpenMeteoAirQualityProvider(ttl_seconds=1800)
    return _air_quality_provider


def use_weather_provider(provider: WeatherProvider) -> None:
    """Override the weather provider (tests inject fakes here)."""
    global _weather_provider
    _weather_provider = provider


def use_air_quality_provider(provider: OpenMeteoAirQualityProvider) -> None:
    """Override the air-quality provider (tests inject fakes here)."""
    global _air_quality_provider
    _air_quality_provider = provider
