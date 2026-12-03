"""Persian text normalization for city search.

Handles the classic Persian input pitfalls: Arabic Yeh/Kaf vs Persian ones,
zero-width non-joiner, Arabic-Indic/Persian digits, diacritics and stray
whitespace. (In v0.2.0 the general-purpose ``text_fa`` package will absorb
and extend this module; keep it importable from here.)
"""

from __future__ import annotations

import unicodedata

# Arabic letters that Persian keyboards/users may emit; map to Persian forms.
_CHAR_MAP = {
    "\u064a": "\u06cc",  # Arabic Yeh ي -> Persian Yeh ی
    "\u0643": "\u06a9",  # Arabic Kaf ك -> Persian Keheh ک
    "\u0623": "\u0627",  # Alef with hamza above -> plain Alef
    "\u0625": "\u0627",  # Alef with hamza below -> plain Alef
    "\u0671": "\u0627",  # Alef wasla -> plain Alef
    "\u0629": "\u0647",  # Teh marbuta -> Heh
    "\u0649": "\u06cc",  # Alef maksura -> Persian Yeh
}
_ZWNJ = "\u200c"
_TATWEEL = "\u0640"
_DIACRITICS = frozenset("\u064b\u064c\u064d\u064e\u064f\u0650\u0651\u0652\u0670") | {_TATWEEL}
_DIGIT_MAP = str.maketrans("٠١٢٣٤٥٦٧٨۹۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_CHAR_TRANSLATION = str.maketrans(_CHAR_MAP)


def normalize_fa(text: str) -> str:
    """Normalize a Persian (or mixed) string for comparison.

    Applies: Unicode NFKC, Arabic->Persian letter folding, removal of ZWNJ and
    diacritics, digit translation to ASCII, lowercasing and whitespace
    collapsing. The result is safe for equality checks and prefix search.
    """
    text = unicodedata.normalize("NFKC", text).translate(_DIGIT_MAP)
    text = text.translate(_CHAR_TRANSLATION)
    text = "".join(ch for ch in text if ch not in _DIACRITICS and ch != _ZWNJ)
    text = " ".join(text.casefold().split())
    return text
