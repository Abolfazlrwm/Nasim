"""Air-quality endpoints: raw reading and group-aware advice."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, Field

from nasim.aqi import AirQuality, AirQualityProvider, AQIAdvice, SensitiveGroup, get_advice
from nasim.cities.repository import CityRepository
from nasim_api.deps import air_quality_provider, city_repository

router = APIRouter(prefix="/v1", tags=["air-quality"])


class AirAdviceResponse(BaseModel):
    """The reading plus the group-aware advice, side by side."""

    air_quality: AirQuality
    advice: AQIAdvice | None = Field(
        default=None, description="null when the reading has no AQI category"
    )
    note_fa: str | None = Field(default=None, description="Why advice is unavailable")


@router.get("/air-quality/{name}", operation_id="v1_get_air_quality")
def get_air_quality(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> AirQuality:
    """US-EPA AQI reading with category, palette color and pollutants.

    Always a model estimate — never a ground-station reading.
    """
    city = city_repo.get_by_name(name, province)
    return air.get_air_quality(city.lat, city.lon)


@router.get("/air-advice/{name}", operation_id="v1_get_air_advice")
def get_air_advice(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    group: Annotated[
        SensitiveGroup, Query(description="گروه حساس برای توصیه")
    ] = SensitiveGroup.NONE,
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> AirAdviceResponse:
    """Reading + advice for a sensitive group, with the medical disclaimer."""
    city = city_repo.get_by_name(name, province)
    quality = air.get_air_quality(city.lat, city.lon)
    if quality.category is None:
        return AirAdviceResponse(
            air_quality=quality,
            note_fa="شاخص کیفیت هوا اکنون در دسترس نیست؛ توصیه‌ای بدون داده ارائه نمی‌شود.",
        )
    return AirAdviceResponse(air_quality=quality, advice=get_advice(quality.category, group))
