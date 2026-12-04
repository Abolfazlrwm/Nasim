"""Daily-brief endpoint: the composed Persian morning card."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel

from nasim.aqi import AirQualityProvider, SensitiveGroup
from nasim.brief import DailyBrief, build_daily_brief, format_daily_brief_fa
from nasim.cities.repository import CityRepository
from nasim.poetry import PoetryRepository
from nasim.weather.base import WeatherProvider
from nasim_api.deps import (
    air_quality_provider,
    city_repository,
    poetry_repository,
    weather_provider,
)

router = APIRouter(prefix="/v1/daily-brief", tags=["daily-brief"])


class DailyBriefResponse(BaseModel):
    """The brief model plus, optionally, the rendered Persian card."""

    brief: DailyBrief
    text_fa: str | None = None


@router.get("/{name}", operation_id="v1_daily_brief")
def get_daily_brief(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    group: Annotated[
        SensitiveGroup, Query(description="گروه حساس برای توصیه‌ی کیفیت هوا")
    ] = SensitiveGroup.NONE,
    day: Annotated[
        str | None, Query(description="تاریخ میلادی YYYY-MM-DD (پیش‌فرض: امروز تهران)")
    ] = None,
    include_text: Annotated[bool, Query(description="متن آماده‌ی فارسی هم برگردانده شود؟")] = False,
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> DailyBriefResponse:
    """Weather + AQI advice + decisions + poem of the day, one deterministic card."""
    effective_day: date | None = None
    if day is not None:
        try:
            effective_day = date.fromisoformat(day)
        except ValueError as error:
            raise ValueError(
                f"قالب تاریخ نامعتبر است: «{day}»؛ از YYYY-MM-DD استفاده کنید."
            ) from error

    brief = build_daily_brief(
        name,
        cities=city_repo,
        weather=weather,
        air=air,
        poetry=poetry,
        group=group,
        province_fa=province,
        day=effective_day,
    )
    return DailyBriefResponse(
        brief=brief,
        text_fa=format_daily_brief_fa(brief) if include_text else None,
    )
