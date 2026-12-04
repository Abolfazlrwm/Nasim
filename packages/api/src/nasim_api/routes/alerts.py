"""Active alerts for a city: thresholds evaluated on current conditions.

v0.9.0: the *caution/warning* thresholds are customizable via query
parameters (the PWA sends the user's saved values). The *danger* tiers
stay evidence-based on purpose — users can decide when a warning starts,
not dilute what counts as an official-grade danger.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, Field

from nasim.alerts import ALERTS_DISCLAIMER_FA, Alert, AlertThresholds, evaluate_alerts
from nasim.aqi import AirQualityProvider, SensitiveGroup
from nasim.cities.models import City
from nasim.cities.repository import CityRepository
from nasim.weather.base import WeatherProvider
from nasim.weather.models import WeatherForecast
from nasim_api.deps import air_quality_provider, city_repository, weather_provider

router = APIRouter(prefix="/v1", tags=["alerts"])

_NO_ALERTS_FA = "هم‌اکنون هشدار فعالی برای این شهر نداریم؛ داده‌ها روزی چند بار به‌روز می‌شوند."


class AlertsResponse(BaseModel):
    """The city, its active alerts and the always-on disclaimer."""

    city: City
    alerts: list[Alert]
    count: int = Field(ge=0)
    thresholds_custom: bool = Field(description="True when user thresholds were applied")
    note_fa: str = Field(description="Shown when there are no alerts")
    disclaimer_fa: str = Field(description="Never removed — these are generic thresholds")


def _custom_thresholds(
    heat_c: float | None,
    wind_kmh: float | None,
    uv_min: float | None,
    rain_mm: float | None,
    aqi_min: int | None,
) -> AlertThresholds | None:
    """Map query overrides onto the caution/warning tiers; None = defaults."""
    overrides: dict[str, float | int] = {}
    if heat_c is not None:
        overrides["heat_caution_c"] = heat_c
    if wind_kmh is not None:
        overrides["wind_caution_kmh"] = wind_kmh
    if uv_min is not None:
        overrides["uv_caution"] = uv_min
    if rain_mm is not None:
        overrides["rain_caution_mm"] = rain_mm
    if aqi_min is not None:
        overrides["aqi_unhealthy"] = aqi_min
    return AlertThresholds(**overrides) if overrides else None


@router.get("/alerts/{name}", operation_id="v1_alerts")
def get_alerts(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    group: Annotated[
        SensitiveGroup, Query(description="گروه حساس؛ برای آن‌ها آستانه‌ی هوا پایین‌تر می‌آید")
    ] = SensitiveGroup.NONE,
    heat_c: Annotated[
        float | None,
        Query(ge=30, le=55, description="آستانه‌ی گرمای شما (دمای احساسی، سلسیوس)"),
    ] = None,
    wind_kmh: Annotated[
        float | None,
        Query(ge=20, le=120, description="آستانه‌ی باد شما (کیلومتر بر ساعت)"),
    ] = None,
    uv_min: Annotated[
        float | None,
        Query(ge=5, le=14, description="آستانه‌ی UV شما (شاخص WHO)"),
    ] = None,
    rain_mm: Annotated[
        float | None,
        Query(ge=5, le=100, description="آستانه‌ی بارش شما (میلی‌متر در روز)"),
    ] = None,
    aqi_min: Annotated[
        int | None,
        Query(ge=50, le=300, description="آستانه‌ی «هوای ناسالم» شما (AQI آمریکا)"),
    ] = None,
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> AlertsResponse:
    """Evaluate the alert engine on today's weather and air quality.

    Default thresholds follow public reference scales (EPA AQI, WHO UV,
    Beaufort-like wind bands). Custom values move only the caution/
    warning tiers; danger tiers stay evidence-based. The disclaimer is
    part of the response.
    """
    city = city_repo.get_by_name(name, province)
    forecast: WeatherForecast = weather.get_forecast(city.lat, city.lon, 1)
    quality = air.get_air_quality(city.lat, city.lon)
    limits = _custom_thresholds(heat_c, wind_kmh, uv_min, rain_mm, aqi_min)
    alerts = evaluate_alerts(
        forecast.current, forecast.daily[0], quality, thresholds=limits, group=group
    )
    return AlertsResponse(
        city=city,
        alerts=alerts,
        count=len(alerts),
        thresholds_custom=limits is not None,
        note_fa=_NO_ALERTS_FA,
        disclaimer_fa=ALERTS_DISCLAIMER_FA,
    )
