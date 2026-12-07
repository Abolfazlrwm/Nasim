"""City endpoints: fuzzy Persian search and exact lookup."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from nasim.cities.directory import DirectoryCity, search_directory
from nasim.cities.models import City
from nasim.cities.repository import CityRepository
from nasim_api.deps import city_repository

router = APIRouter(prefix="/v1/cities", tags=["cities"])


@router.get("", operation_id="v1_search_cities")
def search_cities(
    repo: Annotated[CityRepository, Depends(city_repository)],
    q: Annotated[
        str, Query(min_length=1, max_length=60, description="عبارت جست‌وجو (فارسی یا انگلیسی)")
    ],
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[City]:
    """Search cities by a tolerant Persian/English query, ranked."""
    return repo.search(q, limit)


@router.get("/directory", operation_id="v1_city_directory")
def city_directory(
    q: Annotated[str, Query(max_length=80)] = "",
    province: Annotated[str | None, Query(max_length=80)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> dict[str, int | list[DirectoryCity]]:
    """All administrative cities in the 1404 snapshot; coordinates may be null."""
    matches = search_directory(q, province)
    return {"year": 1404, "total": len(matches), "cities": matches[offset : offset + limit]}


@router.get("/{name}", operation_id="v1_get_city")
def get_city(
    repo: Annotated[CityRepository, Depends(city_repository)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> City:
    """One city by exact Persian name; 404 with a Persian hint if unknown."""
    return repo.get_by_name(name, province)
