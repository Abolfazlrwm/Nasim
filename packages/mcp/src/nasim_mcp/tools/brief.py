"""Composition tools: the deterministic daily brief and city comparison."""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

from nasim.aqi import AirQuality, SensitiveGroup
from nasim.brief import build_daily_brief, format_daily_brief_fa
from nasim.decision import CityComparison, format_comparison_fa
from nasim.decision.compare import compare_cities as _compare_core
from nasim_mcp.context import (
    air_quality_provider,
    city_repository,
    poetry_repository,
    weather_provider,
)

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

_GROUP_VALUES = "none (عموم)، child، elderly، respiratory، heart"


def _air_summary(air: AirQuality | None) -> dict[str, Any]:
    """AQI fields with an explicit null when the source did not answer."""
    return {
        "شاخص_AQI_آمریکا": air.aqi_us if air is not None else None,
        "دسته": air.category.label_fa if air is not None and air.category is not None else None,
        "برآورد_مدل": air.model_estimate if air is not None else None,
    }


def _get_daily_brief(
    city: str,
    group: str = "none",
    day: str | None = None,
) -> dict[str, Any]:
    try:
        sensitive = SensitiveGroup(group)
    except ValueError as error:
        allowed = ", ".join(g.value for g in SensitiveGroup)
        raise ValueError(f"گروه نامعتبر است؛ مقادیر مجاز: {allowed}") from error

    effective_day: date | None = None
    if day is not None:
        try:
            effective_day = date.fromisoformat(day)
        except ValueError as error:
            raise ValueError(
                f"قالب تاریخ نامعتبر است: «{day}»؛ از YYYY-MM-DD استفاده کن."
            ) from error

    brief = build_daily_brief(
        city,
        cities=city_repository(),
        weather=weather_provider(),
        air=air_quality_provider(),
        poetry=poetry_repository(),
        group=sensitive,
        day=effective_day,
    )
    return {
        "شهر": brief.city.name_fa,
        "استان": brief.city.province_fa,
        "تاریخ": f"{brief.weekday_fa} {brief.date_fa}",
        "هوای_الان": {
            "وضعیت": brief.current.condition.label_fa,
            "دما_سلسیوس": brief.current.temperature_c,
            "دمای_احساسی": brief.current.apparent_temperature_c,
            "باد": brief.current.wind_kmh,
        },
        "کیفیت_هوا": _air_summary(brief.air_quality),
        "توصیه": None
        if brief.advice is None
        else {
            "گروه": brief.advice.group.label_fa,
            "عنوان": brief.advice.title_fa,
            "خلاصه": brief.advice.summary_fa,
            "اقدام‌ها": brief.advice.actions_fa,
        },
        "تصمیم‌ها": [
            {
                "فعالیت": r.activity.label_fa,
                "پاسخ": r.verdict.label_fa,
                "دلایل": r.reasons_fa,
            }
            for r in brief.recommendations
        ],
        "شعر_روز": {
            "شماره_غزل": brief.poem.poem.id,
            "مطلع": brief.poem.matla_fa,
            "حال_وهوا": brief.poem.mood.label_fa,
        },
        "متن_بریف": format_daily_brief_fa(brief),
    }


def _compare_cities(city_a: str, city_b: str) -> dict[str, Any]:
    comparison: CityComparison = _compare_core(
        city_a,
        city_b,
        cities=city_repository(),
        weather=weather_provider(),
        air=air_quality_provider(),
    )
    sides = [comparison.city_a, comparison.city_b]
    return {
        "شهر_اول": sides[0].city.name_fa,
        "شهر_دوم": sides[1].city.name_fa,
        "فعالیت": comparison.activity.label_fa,
        "جزئیات": [
            {
                "شهر": side.city.name_fa,
                "وضعیت": side.current.condition.label_fa,
                "دما_سلسیوس": side.current.temperature_c,
                **_air_summary(side.air_quality),
                "پاسخ": side.recommendation.verdict.label_fa,
                "دلایل": side.recommendation.reasons_fa,
            }
            for side in sides
        ],
        "اختلاف_دما_سلسیوس": comparison.temperature_delta_c,
        "اختلاف_AQI": comparison.aqi_delta,
        "نتیجه": comparison.better_city_fa,
        "متن_مقایسه": format_comparison_fa(comparison),
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="get_daily_brief",
        description=(
            "بریف صبحگاهی یک شهر: آب‌وهوای الان + کیفیت هوا با توصیه‌ی گروه‌محور + "
            "پاسخ تصمیم (ورزش در فضای باز) + غزل روز — همه در یک خروجی قطعی با "
            "متن آماده‌ی فارسی. تاریخ‌ها شمسی است."
        ),
    )
    def get_daily_brief_tool(
        city: Annotated[str, Field(description="نام شهر، مثلا «تهران»")],
        group: Annotated[
            str, Field(description=f"گروه حساس؛ مقادیر مجاز: {_GROUP_VALUES}")
        ] = "none",
        day: Annotated[
            str | None,
            Field(description="تاریخ میلادی YYYY-MM-DD برای بریف آن روز (پیش‌فرض: امروز تهران)"),
        ] = None,
    ) -> dict[str, Any]:
        return _get_daily_brief(city, group, day)

    @server.tool(
        name="compare_cities",
        description=(
            "مقایسه‌ی دو شهر برای ورزش در فضای باز همین لحظه: دما، کیفیت هوا، "
            "پاسخ تصمیم برای هر شهر و این‌کدام بهتر است، با متن فارسی آماده."
        ),
    )
    def compare_cities_tool(
        city_a: Annotated[str, Field(description="نام شهر اول")],
        city_b: Annotated[str, Field(description="نام شهر دوم (باید متفاوت باشد)")],
    ) -> dict[str, Any]:
        return _compare_cities(city_a, city_b)
