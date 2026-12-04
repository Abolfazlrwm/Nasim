"""Air quality: models, US AQI categories with Persian names, providers.

The AQI value comes from the provider (Open-Meteo uses the US EPA scale)
and is an *estimate from a chemistry-transport model*, not a ground
station reading. Outputs always carry that disclaimer.
"""

from nasim.aqi.advice import AQIAdvice, SensitiveGroup, get_advice
from nasim.aqi.base import AirQualityProvider
from nasim.aqi.categories import AQICategory, category_for_aqi
from nasim.aqi.models import AirQuality, Pollutant

__all__ = [
    "AQIAdvice",
    "AQICategory",
    "AirQuality",
    "AirQualityProvider",
    "Pollutant",
    "SensitiveGroup",
    "category_for_aqi",
    "get_advice",
]
