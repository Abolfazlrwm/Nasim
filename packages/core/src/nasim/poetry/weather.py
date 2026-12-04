"""Weather → poem: a ghazal that matches today's sky.

The mapping is transparent: weather signals (rain, storm, snow, heat,
clear sky, clouds, wind, night) map to NASIM mood labels, then the ghazal
is chosen deterministically per (mood, day) among ghazals dominated by
that mood. Honest rule-based matching — not a claim about what Hafez
"meant" for any weather.
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from nasim.calendar_fa import gregorian_to_jalali
from nasim.decision.rules import STORM_CONDITIONS, WET_CONDITIONS
from nasim.poetry.models import Poem
from nasim.poetry.mood import Mood, dominant_mood
from nasim.poetry.repository import PoetryRepository
from nasim.poetry.selection import stable_pick
from nasim.weather.models import WeatherForecast

_TEHRAN = ZoneInfo("Asia/Tehran")
_WEATHER_SALT = "nasim-weather-poem-v1"

# weather signal -> candidate moods, in priority order (first match wins)
_WEATHER_MOODS: dict[str, tuple[Mood, ...]] = {
    "storm": (Mood.MYSTICISM,),
    "snow": (Mood.PATIENCE, Mood.NATURE),
    "rain": (Mood.NATURE, Mood.HOPE),
    "heat": (Mood.FREEDOM, Mood.JOY),
    "wind": (Mood.FREEDOM,),
    "cloudy": (Mood.WISDOM, Mood.PATIENCE),
    "clear-day": (Mood.JOY, Mood.NATURE),
    "clear-night": (Mood.MYSTICISM,),
}

_WEATHER_REASON_FA: dict[str, str] = {
    "storm": "برای رعد و برقِ امروز، بیت‌هایی از جنسِ حقیقت‌جویی انتخاب شد.",
    "snow": "برف، آرامشِ صبر می‌خواهد؛ این بیت‌ها با آن هم‌نواست.",
    "rain": "برای بارانِ امروز، بیت‌هایی با بوی گل و امید انتخاب شد.",
    "heat": "در گرمای امروز، بیت‌هایی سبک و آزاد به‌دلت نشست.",
    "wind": "باد امروز پیام آزادگی دارد؛ این بیت‌ها هم‌پروازش‌اند.",
    "cloudy": "ابرهای امروز، هوای پند و تأمل می‌دهند.",
    "clear-day": "آسمان صاف و آفتابی؛ بیت‌هایی با نغمه‌ی شادی.",
    "clear-night": "شبِ صاف برای تأمل و حقیقت‌جویی است.",
}


class WeatherPoem(BaseModel):
    """A ghazal matched to the current weather, with the honest reason."""

    poem: Poem
    mood: Mood
    weather_signal: str
    reason_fa: str
    matla_fa: str
    date_fa: str


def weather_poem(
    repository: PoetryRepository,
    forecast: WeatherForecast,
    *,
    day: date | None = None,
) -> WeatherPoem:
    """Choose the ghazal matching the forecast's current conditions."""
    effective_day = day or datetime.now(_TEHRAN).date()
    signal = _weather_signal(forecast)
    moods = _WEATHER_MOODS[signal]

    poems = repository.all()
    matching = [poem for poem in poems if dominant_mood(poem) in moods]
    pool = matching or poems  # every mood is well populated; fallback is a guard
    key = f"{_WEATHER_SALT}:{signal}:{effective_day.isoformat()}"
    poem = pool[stable_pick(key, len(pool))]

    return WeatherPoem(
        poem=poem,
        mood=dominant_mood(poem) or Mood.WISDOM,
        weather_signal=signal,
        reason_fa=_WEATHER_REASON_FA[signal],
        matla_fa=poem.matla_fa,
        date_fa=gregorian_to_jalali(effective_day).format_fa(),
    )


def _weather_signal(forecast: WeatherForecast) -> str:
    """Map current conditions to a weather signal name (shared rules)."""
    current = forecast.current
    condition = current.condition
    if condition in STORM_CONDITIONS:
        return "storm"
    if condition in WET_CONDITIONS or current.precipitation_mm > 0.0:
        if condition.value.startswith("snow") or condition.value.startswith("freezing"):
            return "snow"
        return "rain"
    if current.temperature_c >= 33:
        return "heat"
    if current.wind_kmh >= 25:
        return "wind"
    cloud = current.cloud_cover_pct if current.cloud_cover_pct is not None else 0.0
    if cloud >= 70:
        return "cloudy"
    return "clear-night" if not current.is_day else "clear-day"
