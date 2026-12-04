"""Hafez poetry: dataset, search, fal, poem-of-the-day, weather→poem.

The bundled dataset contains the public-domain ghazals of Hafez
(495 ghazals, 4,192 couplets); the transcription chain is credited in the
dataset metadata, NOTICE.md and ATTRIBUTION.md. Interpretations and mood
mapping are NASIM-original. Any dataset following the same JSON schema
can replace the bundled one via ``PoetryRepository.from_json``.
"""

from nasim.poetry.daily import PoemOfTheDay, poem_of_the_day
from nasim.poetry.fal import FalResult, fal_hafez, format_fal_fa
from nasim.poetry.models import HafezDataset, Poem
from nasim.poetry.mood import Mood
from nasim.poetry.repository import PoetryRepository
from nasim.poetry.search import PoemHit, search_poems
from nasim.poetry.weather import WeatherPoem, weather_poem

__all__ = [
    "FalResult",
    "HafezDataset",
    "Mood",
    "Poem",
    "PoemHit",
    "PoemOfTheDay",
    "PoetryRepository",
    "WeatherPoem",
    "fal_hafez",
    "format_fal_fa",
    "poem_of_the_day",
    "search_poems",
    "weather_poem",
]
