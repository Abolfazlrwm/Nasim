"""Shared weather rule constants (used by the decision engine and poetry).

Kept public and in one place so every module classifies "wet"/"storm"
conditions identically.
"""

from __future__ import annotations

from nasim.weather.models import WeatherCondition

WET_CONDITIONS = {
    WeatherCondition.DRIZZLE,
    WeatherCondition.FREEZING_DRIZZLE,
    WeatherCondition.RAIN,
    WeatherCondition.FREEZING_RAIN,
    WeatherCondition.SNOW,
    WeatherCondition.SNOW_GRAINS,
    WeatherCondition.RAIN_SHOWERS,
    WeatherCondition.SNOW_SHOWERS,
    WeatherCondition.THUNDERSTORM,
    WeatherCondition.THUNDERSTORM_HAIL,
}

STORM_CONDITIONS = {
    WeatherCondition.THUNDERSTORM,
    WeatherCondition.THUNDERSTORM_HAIL,
    WeatherCondition.FREEZING_RAIN,
    WeatherCondition.FREEZING_DRIZZLE,
}
