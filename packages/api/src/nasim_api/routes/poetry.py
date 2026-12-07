"""Poetry endpoints: fal, search, poem of the day, ghazals, weather matching."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from pydantic import BaseModel, Field

from nasim.cities.repository import CityRepository
from nasim.poetry import (
    FalResult,
    Poem,
    PoemHit,
    PoemOfTheDay,
    PoetryRepository,
    WeatherPoem,
    fal_hafez,
    poem_of_the_day,
    search_poems,
    weather_poem,
)
from nasim.poetry.verse_draw import VerseDraw, draw_verse
from nasim.weather.base import WeatherProvider
from nasim.weather.models import WeatherForecast
from nasim_api.deps import city_repository, poetry_repository, weather_provider

router = APIRouter(prefix="/v1/poetry", tags=["poetry"])


def _parse_day(day: str | None) -> date | None:
    if day is None:
        return None
    try:
        return date.fromisoformat(day)
    except ValueError as error:
        raise ValueError(f"قالب تاریخ نامعتبر است: «{day}»؛ از YYYY-MM-DD استفاده کنید.") from error


@router.get("/fal", operation_id="v1_poetry_fal")
def get_fal(
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
    seed: Annotated[str | None, Query(description="بذر شخصی برای فال تکرارپذیر")] = None,
    day: Annotated[str | None, Query(description="تاریخ میلادی YYYY-MM-DD")] = None,
) -> FalResult:
    """A deterministic Hafez fal (one ghazal per Jalali day; stable per seed)."""
    return fal_hafez(poetry, seed=seed, day=_parse_day(day))


@router.get("/search", operation_id="v1_poetry_search")
def search(
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
    q: Annotated[str, Query(min_length=2, max_length=120, description="متن جست‌وجو")],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[PoemHit]:
    """Couplet-level search over the whole divan (orthography-tolerant)."""
    return search_poems(poetry, q, limit)


@router.get("/poem-of-the-day", operation_id="v1_poem_of_the_day")
def potd(
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
    day: Annotated[str | None, Query(description="تاریخ میلادی YYYY-MM-DD")] = None,
) -> PoemOfTheDay:
    """The ghazal of the Jalali day — same for everyone, Tehran time."""
    return poem_of_the_day(poetry, day=_parse_day(day))


@router.get("/ghazals/{number}", operation_id="v1_get_ghazal")
def ghazal(
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
    number: Annotated[int, Path(ge=1, description="شماره‌ی غزل (۱ تا ۴۹۵)")],
) -> Poem:
    """One full ghazal by number; 404 if out of range."""
    return poetry.get(number)


@router.get("/weather-poem/{name}", operation_id="v1_weather_poem")
def weather_match(
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> WeatherPoem:
    """A ghazal whose mood matches the current weather, with its reason."""
    city = city_repo.get_by_name(name, province)
    forecast: WeatherForecast = weather.get_forecast(city.lat, city.lon, 1)
    return weather_poem(poetry, forecast)


class DrawRequest(BaseModel):
    previous: int | None = Field(default=None, ge=0)


@router.post("/draw", operation_id="v1_draw_verse", response_model=VerseDraw)
def random_fal(
    payload: DrawRequest,
    response: Response,
    poetry: Annotated[PoetryRepository, Depends(poetry_repository)],
) -> VerseDraw:
    """A new couplet and a short editorial reading; no intention text is needed."""
    response.headers["Cache-Control"] = "no-store"
    return draw_verse(poetry, payload.previous)
