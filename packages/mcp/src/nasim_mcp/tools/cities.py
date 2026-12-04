"""City tools: fuzzy Persian search and exact lookup (offline).

Business logic lives in module-level ``*_impl`` functions so tests can
call it directly; ``register`` only wires them onto the MCP server.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

from nasim_mcp.context import city_repository
from nasim_mcp.tools._shared import resolve_city


def _search_cities(query: str, limit: int = 10) -> list[dict[str, Any]]:
    repo = city_repository()
    return [
        {
            "شهر": city.name_fa,
            "نام_انگلیسی": city.name_en,
            "استان": city.province_fa,
            "جمعیت": city.population,
        }
        for city in repo.search(query, limit)
    ]


def _get_city(name: str, province: str | None = None) -> dict[str, Any]:
    city = resolve_city(name, province)
    return {
        "شناسه": city.id,
        "شهر": city.name_fa,
        "نام_انگلیسی": city.name_en,
        "استان": city.province_fa,
        "عرض_جغرافیایی": city.lat,
        "طول_جغرافیایی": city.lon,
        "جمعیت": city.population,
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="search_cities",
        description=(
            "جست‌وجوی شهرهای ایران با نام فارسی یا انگلیسی (تحمل غلط تایپی، "
            "ی/ی عربی، نیم‌فاصله و ارقام فارسی). قبل از ابزارهای آب‌وهوا، "
            "کیفیت هوا یا تصمیم‌ها از این ابزار برای پیدا کردن نام دقیق شهر استفاده کن."
        ),
    )
    def search_cities(
        query: Annotated[str, Field(description="بخشی از نام شهر، فارسی یا انگلیسی")],
        limit: Annotated[int, Field(description="حداکثر تعداد نتایج", ge=1, le=50)] = 10,
    ) -> list[dict[str, Any]]:
        return _search_cities(query, limit)

    @server.tool(
        name="get_city",
        description="اطلاعات یک شهر (مختصات، استان، جمعیت) با نام دقیق فارسی یا انگلیسی.",
    )
    def get_city(
        name: Annotated[str, Field(description="نام شهر، مثلا «تهران» یا «Shiraz»")],
        province: Annotated[
            str | None, Field(description="نام استان برای رفع ابهام شهرهای هم‌نام")
        ] = None,
    ) -> dict[str, Any]:
        return _get_city(name, province)
