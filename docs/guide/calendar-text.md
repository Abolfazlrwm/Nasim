# Calendar & Text

Two small packages make NASIM fully self-contained in Persian: an
exact Jalali calendar with **zero dependencies**, and text utilities
for the way Persian is really typed.

## Jalali calendar

The conversion implements the jalaali algorithm and is verified
against known Nowruz dates and a day-by-day round-trip sweep.

```python
from datetime import date
from nasim.calendar_fa import gregorian_to_jalali, jalali_to_gregorian, weekday_fa

jalali = gregorian_to_jalali(date(2026, 12, 4))
print(jalali.format_fa())  # «۱۳ آذر ۱۴۰۵»
print(weekday_fa(date(2026, 12, 4)))  # «جمعه»

print(jalali_to_gregorian(1405, 9, 13))  # 2026-12-04
```

Month names, weekday names, month lengths and leap years (the 33-year
cycle) are all covered; invalid dates raise typed errors.

## Persian text utilities

```python
from nasim.text_fa import (
    format_temperature_fa,
    normalize_fa,
    to_english_digits,
    to_persian_digits,
)

# Keep the original text for display. Normalize only the lookup key.
assert normalize_fa("\u200fكيش ٩") == "کیش 9"
assert to_english_digits("۱۴۰۵/٠٩/04") == "1405/09/04"
assert to_persian_digits("۱۴۰۵/٠٩/04") == "۱۴۰۵/۰۹/۰۴"

assert format_temperature_fa(12.95) == "۱۳ درجه"
assert format_temperature_fa(-2.25) == "منفی ۲٫۳ درجه"
assert format_temperature_fa(-0.04) == "۰ درجه"
```

`normalize_fa` makes city and poetry searches independent of the keyboard.
It folds Arabic and Persian letterforms, maps digits to ASCII, removes
vowel marks, joiner artifacts and stray direction marks (LRM, RLM, ALM),
and collapses whitespace. Use the digit helpers alone when punctuation
and letterforms must survive the conversion.

Temperatures round to tenths, with exact decimal ties rounded away from
zero. The formatter drops a trailing zero and never writes a minus sign
for a value that rounds to zero. Non-finite inputs raise `ValueError`.

!!! note "MCP tools"
    `to_jalali` / `to_gregorian` expose the calendar over the
    [MCP server](../mcp.md); the gregorian tool validates over-length
    Jalali days (like ۱۳۰۵-۱۲-۳۰) with a round-trip check.
