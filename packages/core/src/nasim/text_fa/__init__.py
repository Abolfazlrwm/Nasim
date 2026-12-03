"""Persian text utilities: digits, normalization and small formatters.

This module is the single home for Persian text logic (moved here from
``nasim.cities.normalize`` in v0.2.0); ``nasim.cities`` re-imports it so
existing import paths keep working.
"""

from nasim.text_fa.digits import to_english_digits, to_persian_digits
from nasim.text_fa.format import format_temperature_fa, format_wind_fa
from nasim.text_fa.normalize import normalize_fa

__all__ = [
    "format_temperature_fa",
    "format_wind_fa",
    "normalize_fa",
    "to_english_digits",
    "to_persian_digits",
]
