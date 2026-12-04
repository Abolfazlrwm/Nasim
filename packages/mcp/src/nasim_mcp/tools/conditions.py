"""Weather & air-quality tools (live Open-Meteo, TTL-cached).

``*_impl`` functions accept optional provider overrides so tests can
inject fakes without touching process-wide context.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

from nasim.aqi import SensitiveGroup, get_advice
from nasim.calendar_fa import gregorian_to_jalali
from nasim.weather.base import WeatherProvider
from nasim_mcp.context import air_quality_provider, weather_provider
from nasim_mcp.tools._shared import city_summary, resolve_city

_MAX_DAYS = 16


def _day_fa(day: date) -> str:
    """Jalali formatted label for a forecast day (``date`` comes typed)."""
    return gregorian_to_jalali(day).format_fa()


def _get_weather(
    city: str, days: int = 1, *, provider: WeatherProvider | None = None
) -> dict[str, Any]:
    target = resolve_city(city)
    forecast = (provider or weather_provider()).get_forecast(target.lat, target.lon, days)
    current = forecast.current
    return {
        **city_summary(target),
        "شرایط_فعلی": {
            "وضعیت": current.condition.label_fa,
            "دما_سلسیوس": current.temperature_c,
            "دمای_احساسی_سلسیوس": current.apparent_temperature_c,
            "رطوبت_درصد": current.humidity_pct,
            "باد_کیلومتر_بر_ساعت": current.wind_kmh,
            "پوشش_ابر_درصد": current.cloud_cover_pct,
            "بارش_میلی‌متر": current.precipitation_mm,
            "روز_یا_شب": "روز" if current.is_day else "شب",
            "زمان": current.time,
        },
        "پیش‌بینی_روزانه": [
            {
                "تاریخ_جلالی": _day_fa(day.date),
                "وضعیت": day.condition.label_fa,
                "بیشینه_دما": day.temperature_max_c,
                "کمینه_دما": day.temperature_min_c,
                "بارش_میلی‌متر": day.precipitation_sum_mm,
                "احتمال_بارش_درصد": day.precipitation_probability_pct,
                "حداکثر_باد": day.wind_max_kmh,
            }
            for day in forecast.daily[: min(days, _MAX_DAYS)]
        ],
        "منبع": forecast.provider,
        "هشدار": "داده‌ها پیش‌بینی مدل‌اند و ممکن است با شرایط واقعی تفاوت داشته باشند.",
    }


def _get_air_quality(city: str, *, provider: Any | None = None) -> dict[str, Any]:
    target = resolve_city(city)
    air = (provider or air_quality_provider()).get_air_quality(target.lat, target.lon)
    if air.aqi_us is None or air.category is None:
        raise ValueError("داده‌ی کیفیت هوا برای این شهر در دسترس نیست")
    category = air.category
    dominant = air.dominant_pollutant
    return {
        **city_summary(target),
        "شاخص_AQI_آمریکا": air.aqi_us,
        "دسته": category.label_fa,
        "محدوده_شاخص": category.range_label_fa,
        "رنگ_EPA": category.color_hex,
        "خلاصه_دسته": category.summary_fa,
        "آلاینده_غالب": dominant.label_fa if dominant is not None else None,
        "آلاینده‌ها_میکروگرم_بر_متر_مکعب": air.pollutants_ug_m3,
        "برآورد_مدل": air.model_estimate,
        "هشدار": (
            "این مقدار برآورد مدل Open-Meteo است و جایگزین اندازه‌گیری ایستگاه‌های سنجش رسمی نیست."
        ),
    }


def _get_air_advice(
    city: str, group: str = "none", *, provider: Any | None = None
) -> dict[str, Any]:
    try:
        sensitive = SensitiveGroup(group)
    except ValueError as error:
        allowed = ", ".join(g.value for g in SensitiveGroup)
        raise ValueError(f"گروه نامعتبر است؛ مقادیر مجاز: {allowed}") from error

    target = resolve_city(city)
    air = (provider or air_quality_provider()).get_air_quality(target.lat, target.lon)
    if air.category is None:
        raise ValueError("داده‌ی کیفیت هوا برای این شهر در دسترس نیست")
    advice = get_advice(air.category, sensitive)
    return {
        **city_summary(target),
        "شاخص_AQI_آمریکا": air.aqi_us,
        "دسته": air.category.label_fa,
        "گروه": advice.group.label_fa,
        "عنوان": advice.title_fa,
        "خلاصه": advice.summary_fa,
        "اقدام‌ها": advice.actions_fa,
        "سلب_مسئولیت": advice.disclaimer_fa,
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="get_weather",
        description=(
            "آب‌وهوای فعلی و پیش‌بینی روزهای آینده برای یک شهر ایران "
            "(Open-Meteo، رایگان؛ داده‌ها برآورد مدل‌اند، نه ایستگاه زمینی)."
        ),
    )
    def get_weather(
        city: Annotated[str, Field(description="نام شهر، مثلا «مشهد»")],
        days: Annotated[int, Field(description="تعداد روزهای پیش‌بینی (۱ تا ۱۶)", ge=1, le=16)] = 1,
    ) -> dict[str, Any]:
        return _get_weather(city, days)

    @server.tool(
        name="get_air_quality",
        description=(
            "شاخص کیفیت هوای US-EPA برای یک شهر ایران با دسته‌بندی فارسی، رنگ رسمی "
            "EPA و آلاینده‌ی غالب. خروجی برآورد مدل است، نه اندازه‌گیری ایستگاه."
        ),
    )
    def get_air_quality(
        city: Annotated[str, Field(description="نام شهر، مثلا «اهواز»")],
    ) -> dict[str, Any]:
        return _get_air_quality(city)

    @server.tool(
        name="get_air_advice",
        description=(
            "توصیه‌ی گروه-محور برای کیفیت هوای فعلی یک شهر؛ گروه حساس را انتخاب کن "
            "(کودک، سالمند، بیمار تنفسی، بیمار قلبی). همیشه با سلب مسئولیت پزشکی."
        ),
    )
    def get_air_advice(
        city: Annotated[str, Field(description="نام شهر")],
        group: Annotated[
            str,
            Field(description="گروه حساس: none (عموم)، child، elderly، respiratory، heart"),
        ] = "none",
    ) -> dict[str, Any]:
        return _get_air_advice(city, group)
