"""Jalali calendar tools (offline, exact jalaali algorithm)."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

from nasim.calendar_fa import gregorian_to_jalali, jalali_to_gregorian, weekday_fa

_DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"


def _to_jalali(gregorian_date: str) -> dict[str, Any]:
    try:
        parsed = date.fromisoformat(gregorian_date)
    except ValueError as error:
        raise ValueError(
            f"قالب تاریخ نامعتبر است: «{gregorian_date}»؛ از YYYY-MM-DD استفاده کن."
        ) from error
    jalali = gregorian_to_jalali(parsed)
    return {
        "میلادی": parsed.isoformat(),
        "شمسی": jalali.format_fa(),
        "شمسی_با_ارقام_لاتین": f"{jalali.year:04d}-{jalali.month:02d}-{jalali.day:02d}",
        "روز_هفته": weekday_fa(parsed),
    }


def _to_gregorian(year: int, month: int, day: int) -> dict[str, Any]:
    try:
        converted = jalali_to_gregorian(year, month, day)
    except ValueError as error:
        raise ValueError(f"تاریخ شمسی نامعتبر است: {year}-{month}-{day}") from error
    # the algorithm accepts over-length days silently (rolls over), so
    # validate with a round-trip: e.g. 1405-12-31 must be rejected
    check = gregorian_to_jalali(converted)
    if (check.year, check.month, check.day) != (year, month, day):
        raise ValueError(f"تاریخ شمسی نامعتبر است: {year}-{month}-{day}")
    return {
        "میلادی": converted.isoformat(),
        "روز_هفته": weekday_fa(converted),
        "بازبینی_شمسی": check.format_fa(),
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="to_jalali",
        description=(
            "تبدیل تاریخ میلادی (YYYY-MM-DD) به تاریخ شمسی با ارقام فارسی و نام روز هفته."
        ),
    )
    def to_jalali_tool(
        gregorian_date: Annotated[
            str, Field(description="تاریخ میلادی با قالب YYYY-MM-DD", pattern=_DATE_PATTERN)
        ],
    ) -> dict[str, Any]:
        return _to_jalali(gregorian_date)

    @server.tool(
        name="to_gregorian",
        description="تبدیل تاریخ شمسی (سال، ماه، روز) به تاریخ میلادی ISO.",
    )
    def to_gregorian_tool(
        year: Annotated[int, Field(description="سال شمسی، مثلا ۱۴۰۵", ge=1178, le=1633)],
        month: Annotated[int, Field(description="ماه شمسی، ۱ تا ۱۲", ge=1, le=12)],
        day: Annotated[int, Field(description="روز شمسی، ۱ تا ۳۱", ge=1, le=31)],
    ) -> dict[str, Any]:
        return _to_gregorian(year, month, day)
