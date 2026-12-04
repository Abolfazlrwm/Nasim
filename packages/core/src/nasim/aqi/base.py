"""Provider interface for air-quality sources.

Mirrors :class:`nasim.weather.base.WeatherProvider`: every AQI source
sits behind this protocol so Open-Meteo can be swapped or faked without
touching call-sites.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from nasim.aqi.models import AirQuality


@runtime_checkable
class AirQualityProvider(Protocol):
    """A source of current air-quality readings."""

    name: str

    def get_air_quality(self, lat: float, lon: float) -> AirQuality:
        """Return the current air-quality estimate for a coordinate."""
        ...
