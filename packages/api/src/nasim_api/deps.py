"""Shared dependencies: repositories and providers for the API layer.

Singletons are created lazily on first use and replaced in tests with
FastAPI's ``dependency_overrides`` — the same provider-injection idea as
the core library and the MCP server.
"""

from __future__ import annotations

from nasim.aqi import AirQualityProvider
from nasim.chat.engine import ChatEngine
from nasim.cities.repository import CityRepository
from nasim.poetry import PoetryRepository
from nasim.weather.base import WeatherProvider
from nasim_api.config import Settings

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


# ---- chat (v1.3.0) ----

_chat_engine: ChatEngine | None = None
_settings: Settings | None = None


def settings() -> Settings:
    """Process-wide Settings (env-prefixed); tests use ``build_app`` injection."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


def chat_engine() -> ChatEngine:
    """The chat engine: provider from env, in-process daily quota.

    No key configured ⇒ ``provider is None`` — the route then answers
    503 with an honest Persian message instead of pretending.
    """
    global _chat_engine
    if _chat_engine is None:
        from nasim.chat import DailyQuota, build_chat_provider
        from nasim.errors import ChatDisabledError

        config = settings()
        provider = None
        if (
            config.chat_provider == "echo"
            or config.chat_api_key
            or (config.chat_provider == "ollama" and config.chat_model)
        ):
            provider = build_chat_provider(
                config.chat_provider, config.chat_api_key, config.chat_model
            )
        elif config.chat_provider not in ("gemini", "openrouter", "ollama", "echo"):
            raise ChatDisabledError(f"unknown chat provider {config.chat_provider!r}")
        if config.shared_state_db:
            from nasim.chat import SqliteDailyQuota

            quota: DailyQuota = SqliteDailyQuota(
                per_identity=config.chat_daily_quota,
                global_budget=config.chat_daily_budget,
                path=config.shared_state_db,
            )
        else:
            quota = DailyQuota(
                per_identity=config.chat_daily_quota,
                global_budget=config.chat_daily_budget,
            )
        _chat_engine = ChatEngine(provider, quota)
    return _chat_engine
