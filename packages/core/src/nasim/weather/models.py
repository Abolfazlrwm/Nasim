"""Typed weather models shared by all providers.

Providers turn their raw payloads into these models; downstream layers
(MCP, API, web) never see provider-specific shapes.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from nasim.enums import FaLabeledEnum


class WeatherCondition(FaLabeledEnum):
    """WMO weather codes (table 4677) grouped into NASIM conditions.

    Each member carries a short Persian label; ``label_fa`` is the display
    text and ``clear_sky``-style semantics follow the WMO meaning.
    """

    CLEAR = "clear"
    MAINLY_CLEAR = "mainly_clear"
    PARTLY_CLOUDY = "partly_cloudy"
    OVERCAST = "overcast"
    FOG = "fog"
    DRIZZLE = "drizzle"
    FREEZING_DRIZZLE = "freezing_drizzle"
    RAIN = "rain"
    FREEZING_RAIN = "freezing_rain"
    SNOW = "snow"
    SNOW_GRAINS = "snow_grains"
    RAIN_SHOWERS = "rain_showers"
    SNOW_SHOWERS = "snow_showers"
    THUNDERSTORM = "thunderstorm"
    THUNDERSTORM_HAIL = "thunderstorm_hail"
    UNKNOWN = "unknown"

    @property
    def label_fa(self) -> str:
        return _CONDITION_LABELS_FA[self]


_CONDITION_LABELS_FA: dict[WeatherCondition, str] = {
    WeatherCondition.CLEAR: "صاف",
    WeatherCondition.MAINLY_CLEAR: "عمدتاً صاف",
    WeatherCondition.PARTLY_CLOUDY: "نیمه‌ابری",
    WeatherCondition.OVERCAST: "ابری",
    WeatherCondition.FOG: "مه",
    WeatherCondition.DRIZZLE: "نم‌نم باران",
    WeatherCondition.FREEZING_DRIZZLE: "نم‌نم باران یخ‌زده",
    WeatherCondition.RAIN: "بارانی",
    WeatherCondition.FREEZING_RAIN: "باران یخ‌زده",
    WeatherCondition.SNOW: "برفی",
    WeatherCondition.SNOW_GRAINS: "دانه‌های برف",
    WeatherCondition.RAIN_SHOWERS: "رگبار باران",
    WeatherCondition.SNOW_SHOWERS: "رگبار برف",
    WeatherCondition.THUNDERSTORM: "رعد و برق",
    WeatherCondition.THUNDERSTORM_HAIL: "رعد و برق همراه با تگرگ",
    WeatherCondition.UNKNOWN: "نامشخص",
}

# WMO code -> condition. Verified against the WMO code table used by
# Open-Meteo (see docs/data-sources.md).
WMO_CONDITIONS: dict[int, WeatherCondition] = {
    0: WeatherCondition.CLEAR,
    1: WeatherCondition.MAINLY_CLEAR,
    2: WeatherCondition.PARTLY_CLOUDY,
    3: WeatherCondition.OVERCAST,
    45: WeatherCondition.FOG,
    48: WeatherCondition.FOG,
    51: WeatherCondition.DRIZZLE,
    53: WeatherCondition.DRIZZLE,
    55: WeatherCondition.DRIZZLE,
    56: WeatherCondition.FREEZING_DRIZZLE,
    57: WeatherCondition.FREEZING_DRIZZLE,
    61: WeatherCondition.RAIN,
    63: WeatherCondition.RAIN,
    65: WeatherCondition.RAIN,
    66: WeatherCondition.FREEZING_RAIN,
    67: WeatherCondition.FREEZING_RAIN,
    71: WeatherCondition.SNOW,
    73: WeatherCondition.SNOW,
    75: WeatherCondition.SNOW,
    77: WeatherCondition.SNOW_GRAINS,
    80: WeatherCondition.RAIN_SHOWERS,
    81: WeatherCondition.RAIN_SHOWERS,
    82: WeatherCondition.RAIN_SHOWERS,
    85: WeatherCondition.SNOW_SHOWERS,
    86: WeatherCondition.SNOW_SHOWERS,
    95: WeatherCondition.THUNDERSTORM,
    96: WeatherCondition.THUNDERSTORM_HAIL,
    99: WeatherCondition.THUNDERSTORM_HAIL,
}


def condition_from_wmo(code: int) -> WeatherCondition:
    """Map a WMO weather code; unknown codes degrade to ``UNKNOWN``."""
    return WMO_CONDITIONS.get(code, WeatherCondition.UNKNOWN)


class CurrentWeather(BaseModel):
    """Current conditions at a point."""

    time: datetime = Field(description="Local time of the observation")
    temperature_c: float
    apparent_temperature_c: float
    humidity_pct: float = Field(ge=0, le=100)
    wind_kmh: float = Field(ge=0)
    wind_direction_deg: float | None = Field(default=None, ge=0, lt=360)
    cloud_cover_pct: float | None = Field(default=None, ge=0, le=100)
    precipitation_mm: float = Field(ge=0)
    weather_code: int
    condition: WeatherCondition
    is_day: bool


class DailyForecast(BaseModel):
    """One forecast day."""

    date: date
    weather_code: int
    condition: WeatherCondition
    temperature_max_c: float
    temperature_min_c: float
    precipitation_sum_mm: float = Field(ge=0)
    precipitation_probability_pct: float | None = Field(default=None, ge=0, le=100)
    wind_max_kmh: float = Field(ge=0)
    sunrise: datetime | None = None
    sunset: datetime | None = None
    uv_index_max: float | None = None


class WeatherForecast(BaseModel):
    """Provider-agnostic weather response."""

    lat: float
    lon: float
    timezone: str
    current: CurrentWeather
    daily: list[DailyForecast]
    provider: str = Field(description="Provider name, e.g. open-meteo")
    fetched_at: datetime = Field(description="UTC time of the fetch")
