"""Build a real-data chat context after the engine admits the request."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from nasim.chat.models import ChatContext
from nasim.errors import ProviderError

if TYPE_CHECKING:
    from nasim.aqi import AirQualityProvider
    from nasim.weather.base import WeatherProvider

ContextInput = ChatContext | Callable[[], ChatContext] | None


def city_conditions(
    label: str, lat: float, lon: float, weather: WeatherProvider, air: AirQualityProvider
) -> ChatContext:
    """Independent source failures omit only the unavailable measurements."""
    try:
        current = weather.get_forecast(lat, lon, 1).current
    except ProviderError:
        current = None
    try:
        quality = air.get_air_quality(lat, lon)
    except ProviderError:
        quality = None
    return ChatContext(
        city_label_fa=label,
        condition_fa=current.condition.label_fa if current else None,
        temp_c=current.temperature_c if current else None,
        aqi_value=quality.aqi_us if quality else None,
        aqi_label_fa=quality.category.label_fa if quality and quality.category else None,
    )
