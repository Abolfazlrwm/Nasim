"""Decision endpoints: should_i, what_to_wear and city comparison."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from nasim.aqi import AirQualityProvider
from nasim.cities.repository import CityRepository
from nasim.decision import Activity, Recommendation, should_i, what_to_wear
from nasim.decision.compare import CityComparison, compare_cities
from nasim.weather.base import WeatherProvider
from nasim_api.deps import air_quality_provider, city_repository, weather_provider

router = APIRouter(prefix="/v1/decisions", tags=["decisions"])


@router.get("/should-i/{name}", operation_id="v1_should_i")
def get_should_i(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    activity: Annotated[Activity, Query(description="فعالیت مورد نظر")] = Activity.OUTDOOR_EXERCISE,
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> Recommendation:
    """Verdict + transparent Persian reasons for one activity, right now."""
    city = city_repo.get_by_name(name, province)
    forecast = weather.get_forecast(city.lat, city.lon, 1)
    return should_i(forecast, activity)


@router.get("/what-to-wear/{name}", operation_id="v1_what_to_wear")
def get_what_to_wear(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> list[str]:
    """Clothing suggestions in Persian for today's conditions."""
    city = city_repo.get_by_name(name, province)
    forecast = weather.get_forecast(city.lat, city.lon, 1)
    return what_to_wear(forecast)


@router.get("/compare", operation_id="v1_compare_cities")
def compare(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
    a: Annotated[str, Query(description="نام شهر اول")],
    b: Annotated[str, Query(description="نام شهر دوم (باید متفاوت باشد)")],
    activity: Annotated[Activity, Query(description="فعالیت مورد نظر")] = Activity.OUTDOOR_EXERCISE,
) -> CityComparison:
    """Two cities side by side (conditions, AQI, verdict) with a Persian winner."""
    return compare_cities(a, b, cities=city_repo, weather=weather, air=air, activity=activity)
