"""Open-Meteo weather provider (free, no API key).

Endpoint and variables are verified against Open-Meteo's official OpenAPI
specification (open-meteo/open-meteo, ``openapi/forecast.yml``); see
docs/data-sources.md. Free-tier terms (non-commercial, daily request
budget) are documented there as well.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx

from nasim.cache import WEATHER_TTL_SECONDS, Cache, InMemoryCache
from nasim.errors import ProviderDataError
from nasim.http import build_client, decode_json_object, request_with_retry
from nasim.weather.base import MAX_FORECAST_DAYS
from nasim.weather.models import (
    CurrentWeather,
    DailyForecast,
    WeatherForecast,
    condition_from_wmo,
)

DEFAULT_BASE_URL = "https://api.open-meteo.com/v1/forecast"

# Variable lists verified against the official spec (current/daily enums).
_CURRENT_VARIABLES = (
    "temperature_2m",
    "relative_humidity_2m",
    "apparent_temperature",
    "is_day",
    "precipitation",
    "weather_code",
    "cloud_cover",
    "wind_speed_10m",
    "wind_direction_10m",
)
_DAILY_VARIABLES = (
    "weather_code",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "precipitation_probability_max",
    "wind_speed_10m_max",
    "sunrise",
    "sunset",
    "uv_index_max",
)


class OpenMeteoWeatherProvider:
    """Weather provider backed by api.open-meteo.com."""

    name = "open-meteo"

    def __init__(
        self,
        client: httpx.Client | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        cache: Cache | None = None,
        ttl_seconds: int = WEATHER_TTL_SECONDS,
    ) -> None:
        self._client = client if client is not None else build_client()
        self._owns_client = client is None
        self._base_url = base_url
        self._cache = cache if cache is not None else InMemoryCache()
        self._ttl_seconds = ttl_seconds

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def get_forecast(self, lat: float, lon: float, days: int = 1) -> WeatherForecast:
        days = max(1, min(days, MAX_FORECAST_DAYS))
        cache_key = f"weather:{self.name}:{lat:.4f}:{lon:.4f}:{days}"
        cached = self._cache.get(cache_key)
        if isinstance(cached, WeatherForecast):
            return cached

        payload = self._fetch(lat, lon, days)
        forecast = _parse_forecast(payload, lat, lon, self.name)
        self._cache.set(cache_key, forecast, self._ttl_seconds)
        return forecast

    def _fetch(self, lat: float, lon: float, days: int) -> dict[str, Any]:
        params: dict[str, Any] = {
            "latitude": lat,
            "longitude": lon,
            "current": ",".join(_CURRENT_VARIABLES),
            "daily": ",".join(_DAILY_VARIABLES),
            "timezone": "auto",
            "forecast_days": days,
        }
        response = request_with_retry(self._client, "GET", self._base_url, params=params)
        payload = decode_json_object(response, "open-meteo forecast")
        if "current" not in payload:
            # Open-Meteo returns 200 with {"error": true, "reason": ...} on
            # quota/param problems; surface that as a provider error.
            reason = payload.get("reason", "unknown error")
            raise ProviderDataError(f"open-meteo error response: {reason}")
        return payload


def _daily(row: tuple[Any, ...]) -> DailyForecast | None:
    """One forecast day, or None when the model left a required value empty.

    Open-Meteo reports unavailable model output as ``null``. Dropping that
    day keeps the rest of the forecast and never invents a temperature.
    """
    date_raw, code, tmax, tmin, prec, pop, wind, sunrise, sunset, uv = row
    if None in (date_raw, code, tmax, tmin, prec, wind):
        return None
    return DailyForecast(
        date=date_raw,
        weather_code=code,
        condition=condition_from_wmo(int(code)),
        temperature_max_c=tmax,
        temperature_min_c=tmin,
        precipitation_sum_mm=prec,
        precipitation_probability_pct=pop,
        wind_max_kmh=wind,
        sunrise=sunrise,
        sunset=sunset,
        uv_index_max=uv,
    )


def _parse_forecast(
    payload: dict[str, Any], lat: float, lon: float, provider: str
) -> WeatherForecast:
    try:
        current_raw = payload["current"]
        current = CurrentWeather(
            time=current_raw["time"],
            temperature_c=current_raw["temperature_2m"],
            apparent_temperature_c=current_raw["apparent_temperature"],
            humidity_pct=current_raw["relative_humidity_2m"],
            wind_kmh=current_raw["wind_speed_10m"],
            wind_direction_deg=current_raw.get("wind_direction_10m"),
            cloud_cover_pct=current_raw.get("cloud_cover"),
            precipitation_mm=current_raw["precipitation"],
            weather_code=current_raw["weather_code"],
            condition=condition_from_wmo(int(current_raw["weather_code"])),
            is_day=bool(current_raw["is_day"]),
        )
        daily_raw = payload["daily"]
        rows = zip(
            daily_raw["time"],
            daily_raw["weather_code"],
            daily_raw["temperature_2m_max"],
            daily_raw["temperature_2m_min"],
            daily_raw["precipitation_sum"],
            daily_raw["precipitation_probability_max"],
            daily_raw["wind_speed_10m_max"],
            daily_raw["sunrise"],
            daily_raw["sunset"],
            daily_raw["uv_index_max"],
            strict=True,
        )
        daily = [day for day in (_daily(row) for row in rows) if day is not None]
    except (KeyError, TypeError, ValueError) as exc:
        raise ProviderDataError(f"unexpected open-meteo payload: {exc}") from exc

    return WeatherForecast(
        lat=float(payload.get("latitude", lat)),
        lon=float(payload.get("longitude", lon)),
        timezone=str(payload.get("timezone", "UTC")),
        current=current,
        daily=daily,
        provider=provider,
        fetched_at=datetime.now(UTC),
    )
