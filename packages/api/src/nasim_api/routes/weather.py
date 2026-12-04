"""Weather endpoint: current conditions and daily forecast."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from nasim.cities.repository import CityRepository
from nasim.weather.base import MAX_FORECAST_DAYS, WeatherProvider
from nasim.weather.models import WeatherForecast
from nasim_api.deps import city_repository, weather_provider

router = APIRouter(prefix="/v1/weather", tags=["weather"])


@router.get("/{name}", operation_id="v1_get_weather")
def get_weather(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    days: Annotated[int, Query(ge=1, le=MAX_FORECAST_DAYS, description="تعداد روزهای پیش‌بینی")] = 3,
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> WeatherForecast:
    """Current conditions plus up to 16 forecast days for one city."""
    city = city_repo.get_by_name(name, province)
    return weather.get_forecast(city.lat, city.lon, days)
