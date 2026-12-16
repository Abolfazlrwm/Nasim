"""Persian ↔ English digit conversion."""

from __future__ import annotations

_ASCII_DIGITS = "0123456789"
_PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_ARABIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"

_TO_PERSIAN = str.maketrans(_ASCII_DIGITS + _ARABIC_DIGITS, _PERSIAN_DIGITS * 2)
_TO_ASCII = str.maketrans(_PERSIAN_DIGITS + _ARABIC_DIGITS, _ASCII_DIGITS * 2)


def to_persian_digits(text: str) -> str:
    """Convert ASCII and Arabic-Indic digits in ``text`` to Persian digits (۰-۹).

    Persian digits are the default for user-facing NASIM output; there is
    no Arabic-Indic variant (۰-۹ is the Iranian convention).
    """
    return text.translate(_TO_PERSIAN)


def to_english_digits(text: str) -> str:
    """Convert Persian (۰-۹) and Arabic (٠-٩) digits to ASCII digits."""
    return text.translate(_TO_ASCII)
