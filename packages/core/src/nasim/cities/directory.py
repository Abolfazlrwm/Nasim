"""Administrative cities, including places without a verified weather point."""

from __future__ import annotations

import json
from functools import lru_cache
from importlib.resources import files

from pydantic import BaseModel, ConfigDict

from nasim.cities.normalize import normalize_fa


class DirectoryCity(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: int  # stable client bookmark id
    admin_id: int
    name_fa: str
    name_en: str
    province_fa: str
    province_en: str
    county_fa: str
    alias: str
    lat: float | None
    lon: float | None
    coordinate_source: str | None
    geonames_id: int | None


@lru_cache(maxsize=1)
def directory() -> tuple[DirectoryCity, ...]:
    raw = files("nasim").joinpath("data/iran_directory.json").read_text(encoding="utf-8")
    return tuple(DirectoryCity.model_validate(row) for row in json.loads(raw)["cities"])


@lru_cache(maxsize=1)
def by_admin_id() -> dict[int, DirectoryCity]:
    return {city.admin_id: city for city in directory()}


def search_directory(query: str, province: str | None = None) -> list[DirectoryCity]:
    term = normalize_fa(query).replace(" ", "")
    region = normalize_fa(province) if province else None
    result: list[DirectoryCity] = []
    for city in directory():
        if region and normalize_fa(city.province_fa) != region:
            continue
        fields = (city.name_fa, city.name_en, city.alias, city.county_fa, city.province_fa)
        if not term or any(term in normalize_fa(field).replace(" ", "") for field in fields):
            result.append(city)
    return result
