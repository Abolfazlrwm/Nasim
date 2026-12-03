"""Persian weekday names for the Jalali week (Saturday first)."""

from __future__ import annotations

from datetime import date

_WEEKDAY_NAMES_FA = {
    5: "شنبه",  # Python: Monday=0 ... Saturday=5, Sunday=6
    6: "یکشنبه",
    0: "دوشنبه",
    1: "سه‌شنبه",
    2: "چهارشنبه",
    3: "پنجشنبه",
    4: "جمعه",
}


def weekday_fa(value: date) -> str:
    """Persian weekday name for a Gregorian date (شنبه starts the week)."""
    return _WEEKDAY_NAMES_FA[value.weekday()]


def is_weekend_fa(value: date) -> bool:
    """Iranian weekend: Thursday afternoon + Friday; NASIM counts Friday only."""
    return value.weekday() == 4  # Friday
