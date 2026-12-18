"""Persian text normalization (single home; used by cities search too).

Handles the classic Persian input pitfalls: Arabic Yeh/Kaf vs Persian ones,
zero-width non-joiner, tatweel, diacritics, Arabic-Indic/Persian digits and
stray whitespace.
"""

from __future__ import annotations

import unicodedata

from nasim.text_fa.digits import to_english_digits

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
# Direction markers copied from RTL interfaces are not part of a search key.
_DIRECTION_MARKS = frozenset("\u200e\u200f\u061c")
_CHAR_TRANSLATION = str.maketrans(_CHAR_MAP)


def normalize_fa(text: str) -> str:
    """Normalize a Persian (or mixed) string for comparison.

    Applies: Unicode NFKC, Arabic->Persian letter folding, removal of ZWNJ
    and diacritics/tatweel, digit translation to ASCII, lowercasing and
    whitespace collapsing. The result is safe for equality checks and
    prefix search.
    """
    text = to_english_digits(unicodedata.normalize("NFKC", text))
    text = text.translate(_CHAR_TRANSLATION)
    text = "".join(
        ch for ch in text if ch not in _DIACRITICS and ch != _ZWNJ and ch not in _DIRECTION_MARKS
    )
    text = " ".join(text.casefold().split())
    return text
