"""Open-Meteo air-quality provider (free, no API key).

Endpoint and variables verified against the official OpenAPI spec
(open-meteo/open-meteo, ``openapi/air-quality.yml``) plus a recorded live
response; per-pollutant ``us_aqi_*`` sub-index keys are verified live (the
spec does not list them yet) and are treated as optional — see
docs/data-sources.md.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import httpx

from nasim.aqi.categories import category_for_aqi
from nasim.aqi.models import (
    US_AQI_SUBINDEX_KEYS,
    AirQuality,
    Pollutant,
)
from nasim.cache import AQI_TTL_SECONDS, Cache, InMemoryCache
from nasim.errors import ProviderDataError
from nasim.http import build_client, decode_json_object, request_with_retry

DEFAULT_BASE_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# Variable list verified against the official spec; us_aqi_* sub-indices are
# additionally accepted when the API returns them (verified live).
_CURRENT_VARIABLES = (
    "pm10",
    "pm2_5",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "us_aqi",
    "us_aqi_pm2_5",
    "us_aqi_pm10",
    "us_aqi_nitrogen_dioxide",
    "us_aqi_ozone",
    "us_aqi_sulphur_dioxide",
    "us_aqi_carbon_monoxide",
)


class OpenMeteoAirQualityProvider:
    """Air-quality provider backed by air-quality-api.open-meteo.com."""

    name = "open-meteo"

    def __init__(
        self,
        client: httpx.Client | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        cache: Cache | None = None,
        ttl_seconds: int = AQI_TTL_SECONDS,
    ) -> None:
        self._client = client if client is not None else build_client()
        self._owns_client = client is None
        self._base_url = base_url
        self._cache = cache if cache is not None else InMemoryCache()
        self._ttl_seconds = ttl_seconds

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def get_air_quality(self, lat: float, lon: float) -> AirQuality:
        cache_key = f"aqi:{self.name}:{lat:.4f}:{lon:.4f}"
        cached = self._cache.get(cache_key)
        if isinstance(cached, AirQuality):
            return cached

        params: dict[str, Any] = {
            "latitude": lat,
            "longitude": lon,
            "current": ",".join(_CURRENT_VARIABLES),
            "timezone": "auto",
            "forecast_days": 1,
        }
        response = request_with_retry(self._client, "GET", self._base_url, params=params)
        payload = decode_json_object(response, "open-meteo air-quality")
        if "current" not in payload:
            reason = payload.get("reason", "unknown error")
            raise ProviderDataError(f"open-meteo air-quality error: {reason}")
        air_quality = _parse_air_quality(payload, lat, lon, self.name)
        self._cache.set(cache_key, air_quality, self._ttl_seconds)
        return air_quality


def _parse_air_quality(
    payload: dict[str, Any], lat: float, lon: float, provider: str
) -> AirQuality:
    try:
        current = payload["current"]
    except KeyError as exc:
        raise ProviderDataError(f"missing 'current' block: {exc}") from exc

    try:
        pollutants = {
            pollutant: float(current[name])
            for name, pollutant in _POLLUTANT_FIELDS.items()
            if current.get(name) is not None
        }
    except (TypeError, ValueError) as exc:
        raise ProviderDataError(f"invalid pollutant value: {exc}") from exc

    try:
        raw_aqi = current.get("us_aqi")
        aqi_us = int(raw_aqi) if raw_aqi is not None else None
        sub_indices = {
            pollutant: int(current[key])
            for key, pollutant in US_AQI_SUBINDEX_KEYS.items()
            if current.get(key) is not None
        }
    except (TypeError, ValueError) as exc:
        raise ProviderDataError(f"invalid AQI value: {exc}") from exc

    dominant: Pollutant | None = None
    if sub_indices:
        dominant = max(sub_indices, key=lambda p: sub_indices[p])

    return AirQuality(
        lat=float(payload.get("latitude", lat)),
        lon=float(payload.get("longitude", lon)),
        time=datetime.fromisoformat(current["time"]),
        aqi_us=aqi_us,
        category=category_for_aqi(aqi_us) if aqi_us is not None else None,
        dominant_pollutant=dominant,
        pollutants_ug_m3=pollutants,
        provider=provider,
    )


_POLLUTANT_FIELDS: dict[str, Pollutant] = {
    "pm2_5": Pollutant.PM2_5,
    "pm10": Pollutant.PM10,
    "ozone": Pollutant.O3,
    "nitrogen_dioxide": Pollutant.NO2,
    "sulphur_dioxide": Pollutant.SO2,
    "carbon_monoxide": Pollutant.CO,
}
