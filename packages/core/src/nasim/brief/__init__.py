"""The daily brief: one deterministic Persian morning summary per city.

``build_daily_brief`` composes the Phase-1 capabilities (weather, air
quality, decision engine, poetry, Jalali calendar) into a single
model — the same data the MCP ``get_daily_brief`` tool and the future
PWA "morning card" render. Formatting is separate
(:func:`format_daily_brief_fa`) so callers can render their own UI.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from nasim.aqi import AirQuality, AirQualityProvider, AQIAdvice, SensitiveGroup, get_advice
from nasim.calendar_fa import gregorian_to_jalali, weekday_fa
from nasim.cities.models import City
from nasim.cities.repository import CityRepository
from nasim.decision import Activity, Recommendation, should_i
from nasim.errors import CityNotFoundError, ProviderError
from nasim.poetry import PoemOfTheDay, PoetryRepository, poem_of_the_day
from nasim.weather.base import WeatherProvider
from nasim.weather.models import CurrentWeather

_TEHRAN = ZoneInfo("Asia/Tehran")


class DailyBrief(BaseModel):
    """Everything the morning card needs, resolved for one city and day."""

    city: City
    day: date
    date_fa: str
    weekday_fa: str
    current: CurrentWeather
    air_quality: AirQuality | None = Field(
        default=None, description="None when the air-quality source did not answer"
    )
    advice: AQIAdvice | None = Field(
        default=None, description="None when no AQI category is available; never guessed"
    )
    recommendations: list[Recommendation] = Field(default_factory=list)
    poem: PoemOfTheDay


def build_daily_brief(
    city_name: str,
    *,
    cities: CityRepository,
    weather: WeatherProvider,
    air: AirQualityProvider,
    poetry: PoetryRepository,
    group: SensitiveGroup = SensitiveGroup.NONE,
    activities: Sequence[Activity] = (Activity.OUTDOOR_EXERCISE,),
    province_fa: str | None = None,
    day: date | None = None,
) -> DailyBrief:
    """Compose today's brief for ``city_name``.

    ``day`` defaults to today in Tehran time (same anchor as the fal and
    the poem of the day) and can be pinned for deterministic tests.
    """
    try:
        city = cities.get_by_name(city_name, province_fa)
    except CityNotFoundError as error:
        raise ValueError(
            f"شهری با نام «{city_name}» پیدا نشد؛ از جست‌وجوی فازی شهرها استفاده کنید."
        ) from error

    effective_day = day or datetime.now(_TEHRAN).date()

    forecast = weather.get_forecast(city.lat, city.lon, 1)
    # Weather-based parts of the brief stay useful when AQI is unavailable;
    # a missing reading is reported as missing, never replaced with zero.
    try:
        air_quality: AirQuality | None = air.get_air_quality(city.lat, city.lon)
    except ProviderError:
        air_quality = None
    category = air_quality.category if air_quality is not None else None

    return DailyBrief(
        city=city,
        day=effective_day,
        date_fa=gregorian_to_jalali(effective_day).format_fa(),
        weekday_fa=weekday_fa(effective_day),
        current=forecast.current,
        air_quality=air_quality,
        advice=get_advice(category, group) if category is not None else None,
        recommendations=[should_i(forecast, activity) for activity in activities],
        poem=poem_of_the_day(poetry, day=effective_day),
    )


def _num_fa(value: float) -> str:
    """Format a number with Persian digits, dropping trailing ``.0``."""
    from nasim.text_fa import to_persian_digits

    return to_persian_digits(f"{value:g}")


def format_daily_brief_fa(brief: DailyBrief) -> str:
    """Render the brief as warm, honest Persian text (no emoji)."""
    lines: list[str] = []
    aqi = brief.air_quality

    lines.append(f"بریف صبحگاهی — {brief.city.name_fa} · {brief.weekday_fa} {brief.date_fa}")

    current = brief.current
    feels = current.apparent_temperature_c
    lines.append(
        f"هوای الان: {current.condition.label_fa}، {_num_fa(current.temperature_c)} درجه "
        f"(احساس {_num_fa(feels)})، رطوبت {_num_fa(current.humidity_pct)}٪، "
        f"باد {_num_fa(current.wind_kmh)} کیلومتر بر ساعت"
    )

    if aqi is None or aqi.aqi_us is None or aqi.category is None or brief.advice is None:
        lines.append("کیفیت هوا: داده‌ی شاخص اکنون در دسترس نیست؛ عددی جایگزین نشده است.")
    else:
        dominant = aqi.dominant_pollutant.label_fa if aqi.dominant_pollutant is not None else None
        aqi_line = (
            f"کیفیت هوا: شاخص {_num_fa(aqi.aqi_us)} — {aqi.category.label_fa} "
            "(برآورد مدل، نه ایستگاه زمینی)"
        )
        if dominant:
            aqi_line += f" · آلاینده‌ی غالب: {dominant}"
        lines.append(aqi_line)
        lines.append(
            "توصیه "
            f"({brief.advice.group.label_fa}): "
            f"{brief.advice.title_fa} — {brief.advice.summary_fa}"
        )
        for action in brief.advice.actions_fa:
            lines.append(f"· {action}")

    for recommendation in brief.recommendations:
        reasons = "؛ ".join(recommendation.reasons_fa)
        suffix = f" ({reasons})" if reasons else ""
        lines.append(
            f"{recommendation.activity.label_fa}: {recommendation.verdict.label_fa}{suffix}"
        )

    lines.append(f"شعر روز — غزل {_num_fa(brief.poem.poem.id)}: «{brief.poem.matla_fa}»")
    lines.append(
        "این بریف روی پیش‌بینی مدل استوار است؛ برای تصمیم‌های مهم سلامت، "
        "پیشنهاد مراجع رسمی را هم ببینید."
    )
    return "\n".join(lines)


__all__ = ["DailyBrief", "build_daily_brief", "format_daily_brief_fa"]
