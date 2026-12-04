"""Active alerts for a city: thresholds evaluated on current conditions."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, Field

from nasim.alerts import ALERTS_DISCLAIMER_FA, Alert, evaluate_alerts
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
    note_fa: str = Field(description="Shown when there are no alerts")
    disclaimer_fa: str = Field(description="Never removed — these are generic thresholds")


@router.get("/alerts/{name}", operation_id="v1_alerts")
def get_alerts(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    group: Annotated[
        SensitiveGroup, Query(description="گروه حساس؛ برای آن‌ها آستانه‌ی هوا پایین‌تر می‌آید")
    ] = SensitiveGroup.NONE,
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> AlertsResponse:
    """Evaluate the alert engine on today's weather and air quality.

    Alert thresholds follow public reference scales (EPA AQI, WHO UV,
    Beaufort-like wind bands); the disclaimer is part of the response.
    """
    city = city_repo.get_by_name(name, province)
    forecast: WeatherForecast = weather.get_forecast(city.lat, city.lon, 1)
    quality = air.get_air_quality(city.lat, city.lon)
    alerts = evaluate_alerts(forecast.current, forecast.daily[0], quality, group=group)
    return AlertsResponse(
        city=city,
        alerts=alerts,
        count=len(alerts),
        note_fa=_NO_ALERTS_FA,
        disclaimer_fa=ALERTS_DISCLAIMER_FA,
    )
