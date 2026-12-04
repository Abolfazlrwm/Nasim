"""Poem of the day: one ghazal per Jalali day, deterministic and stable."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel

from nasim.calendar_fa import gregorian_to_jalali
from nasim.poetry.models import Poem
from nasim.poetry.mood import Mood, dominant_mood
from nasim.poetry.repository import PoetryRepository
from nasim.poetry.selection import stable_pick

_TEHRAN = ZoneInfo("Asia/Tehran")
_POTD_SALT = "nasim-potd-v1"


class PoemOfTheDay(BaseModel):
    """The ghazal chosen for a Jalali day, with its mood and date."""

    poem: Poem
    mood: Mood
    date_fa: str
    matla_fa: str


def poem_of_the_day(repository: PoetryRepository, *, day: date | None = None) -> PoemOfTheDay:
    """Pick the ghazal of the given day (default: today in Tehran time).

    One ghazal per day, same for everyone — a daily reading rhythm; use
    :func:`nasim.poetry.fal.fal_hafez` for personal draws.
    """
    effective_day = day or datetime.now(_TEHRAN).date()
    poems = repository.all()
    key = f"{_POTD_SALT}:{effective_day.isoformat()}"
    poem = poems[stable_pick(key, len(poems))]
    jalali = gregorian_to_jalali(effective_day)
    return PoemOfTheDay(
        poem=poem,
        mood=dominant_mood(poem) or Mood.WISDOM,
        date_fa=jalali.format_fa(),
        matla_fa=poem.matla_fa,
    )
