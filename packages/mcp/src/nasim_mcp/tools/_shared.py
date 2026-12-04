"""Shared helpers for NASIM MCP tools (city resolution, result shaping)."""

from __future__ import annotations

from typing import Any

from nasim.cities.models import City
from nasim.errors import CityNotFoundError
from nasim_mcp.context import city_repository


def resolve_city(name: str, province_fa: str | None = None) -> City:
    """Resolve a city by Persian or English name; helpful error on miss."""
    try:
        return city_repository().get_by_name(name, province_fa)
    except CityNotFoundError as error:
        raise ValueError(
            f"شهری با نام «{name}» پیدا نشد. "
            "از ابزار search_cities برای پیدا کردن نام درست شهر استفاده کن."
        ) from error


def city_summary(city: City) -> dict[str, Any]:
    """Compact city descriptor reused across tool outputs."""
    return {
        "شهر": city.name_fa,
        "استان": city.province_fa,
        "عرض_جغرافیایی": city.lat,
        "طول_جغرافیایی": city.lon,
    }
