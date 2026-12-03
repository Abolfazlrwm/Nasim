"""Persian (Jalali) calendar: Gregorian ↔ Jalali conversion and names.

Pure-Python implementation of the widely-used ``jalaali`` algorithm
(33-year cycle, by Behrang Noruzi Niya / jalaali-js, MIT) — no external
dependency, exact over the algorithm's supported range (Jalali years
1178–1633 ≈ Gregorian 1799–2254). Verified in tests against known
Nowruz anchors and a 21-year daily roundtrip.
"""

from nasim.calendar_fa.jalali import (
    JalaliDate,
    JalaliMonth,
    gregorian_to_jalali,
    is_jalali_leap,
    jalali_month_length,
    jalali_to_gregorian,
)
from nasim.calendar_fa.names import weekday_fa

__all__ = [
    "JalaliDate",
    "JalaliMonth",
    "gregorian_to_jalali",
    "is_jalali_leap",
    "jalali_month_length",
    "jalali_to_gregorian",
    "weekday_fa",
]
