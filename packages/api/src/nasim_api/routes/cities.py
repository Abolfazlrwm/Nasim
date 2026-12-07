"""City endpoints: fuzzy Persian search and exact lookup."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel

from nasim.cities.directory import DirectoryCity, by_admin_id, search_directory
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


class DirectoryPage(BaseModel):
    year: int
    total: int
    next_offset: int | None
    cities: list[DirectoryCity]


@router.get("/directory", operation_id="v1_city_directory")
def city_directory(
    q: Annotated[str, Query(max_length=80)] = "",
    province: Annotated[str | None, Query(max_length=80)] = None,
    has_coordinates: bool | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> DirectoryPage:
    """All administrative cities in the 1404 snapshot; coordinates may be null."""
    matches = search_directory(q, province, has_coordinates=has_coordinates)
    end = offset + limit
    return DirectoryPage(
        year=1404,
        total=len(matches),
        next_offset=end if end < len(matches) else None,
        cities=matches[offset:end],
    )


@router.get("/directory/{admin_id}", operation_id="v1_directory_city")
def directory_city(admin_id: Annotated[int, Path(ge=1)]) -> DirectoryCity:
    """Resolve an administrative id, including cities with no documented point."""
    city = by_admin_id().get(admin_id)
    if city is None:
        raise HTTPException(
            status_code=404, detail={"code": "unknown_city", "message_fa": "شهر یافت نشد."}
        )
    return city


@router.get("/{name}", operation_id="v1_get_city")
def get_city(
    repo: Annotated[CityRepository, Depends(city_repository)],
    name: Annotated[str, Path(description="نام دقیق شهر")],
    province: Annotated[str | None, Query(description="برای رفع ابهام شهرهای هم‌نام")] = None,
) -> City:
    """One city by exact Persian name; 404 with a Persian hint if unknown."""
    return repo.get_by_name(name, province)
