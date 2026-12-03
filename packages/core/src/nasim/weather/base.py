"""Provider interfaces for weather and air quality.

Every external data source sits behind one of these protocols so sources can
be swapped, combined or failed over without touching call-sites.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from nasim.weather.models import WeatherForecast

MAX_FORECAST_DAYS = 16  # Open-Meteo limit (verified against its OpenAPI spec)


@runtime_checkable
class WeatherProvider(Protocol):
    """A source of current conditions and daily forecasts."""

    name: str

    def get_forecast(self, lat: float, lon: float, days: int = 1) -> WeatherForecast:
        """Return current weather plus up to ``days`` forecast days."""
        ...
