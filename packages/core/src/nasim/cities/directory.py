"""Administrative cities, including places without a verified weather point."""

from __future__ import annotations

import json
from dataclasses import dataclass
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


@dataclass(frozen=True, slots=True)
class _SearchRow:
    city: DirectoryCity
    names: tuple[str, ...]
    provinces: tuple[str, ...]
    county: str


def _key(value: str) -> str:
    return normalize_fa(value).replace(" ", "")


@lru_cache(maxsize=1)
def _search_index() -> tuple[_SearchRow, ...]:
    # The snapshot is immutable. Normalize its fields once per process,
    # never cache arbitrary user queries or entire pages of results.
    return tuple(
        _SearchRow(
            city,
            tuple(_key(s) for s in (city.name_fa, city.name_en, city.alias) if s),
            tuple(_key(s) for s in (city.province_fa, city.province_en) if s),
            _key(city.county_fa),
        )
        for city in directory()
    )


def search_directory(
    query: str, province: str | None = None, *, has_coordinates: bool | None = None
) -> list[DirectoryCity]:
    """Exact city/alias, prefix, substring, then county/province matches.

    Within each group preserve snapshot order so pages are stable. An empty
    query enumerates matching cities in their original directory order.
    """
    term = _key(query)
    region = _key(province) if province else None
    groups: list[list[DirectoryCity]] = [[], [], [], []]
    for row in _search_index():
        if region and region not in row.provinces:
            continue
        if has_coordinates is not None and (row.city.lat is not None) != has_coordinates:
            continue
        if not term or term in row.names:
            groups[0].append(row.city)
        elif any(name.startswith(term) for name in row.names):
            groups[1].append(row.city)
        elif any(term in name for name in row.names):
            groups[2].append(row.city)
        elif term in row.county or any(term in province_name for province_name in row.provinces):
            groups[3].append(row.city)
    return [city for group in groups for city in group]
