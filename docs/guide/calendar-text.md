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
from nasim.text_fa import to_persian_digits, normalize_fa

to_persian_digits("2026-12-04")  # «۲۰۲۶-۱۲-۰۴»
normalize_fa("کـشــورAli")  # unify ي→ی، ك→ک, strip ZWNJ runs, ...
```

`normalize_fa` is the workhorse behind fuzzy city search and poetry
search: it unifies Arabic and Persian letterforms, normalizes digits,
collapses whitespace/ZWNJ oddities and strips diacritics.

!!! note "MCP tools"
    `to_jalali` / `to_gregorian` expose the calendar over the
    [MCP server](../mcp.md); the gregorian tool validates over-length
    Jalali days (like ۱۳۰۵-۱۲-۳۰) with a round-trip check.
