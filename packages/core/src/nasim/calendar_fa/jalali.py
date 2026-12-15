"""Core Jalali conversion algorithm.

A careful Python port of the ``jalaali-js`` algorithm (MIT, by Behrang
Noruzi Niya and contributors), the de-facto standard for Gregorian ↔
Jalali conversion used across many languages. Do not "simplify" it: the
breaks table encodes the historical irregular 33-year cycles and is
required for exactness. Tests (``test_calendar_fa.py``) pin known
Nowruz anchors and a daily roundtrip over two decades.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum

# Supported Jalali year range (kept wide; outside it the algorithm is not exact).
MIN_JALALI_YEAR = 1178
MAX_JALALI_YEAR = 1633

_BREAKS = (
    -61,
    9,
    38,
    199,
    426,
    686,
    756,
    818,
    1111,
    1181,
    1210,
    1635,
    2060,
    2097,
    2192,
    2262,
    2324,
    2394,
    2456,
    3178,
)


def _div(a: int, b: int) -> int:
    """Truncated division (toward zero), matching jalaali-js's ``~~(a / b)``.

    The reference algorithm relies on truncation for negative operands
    (e.g. ``div(-5, 6) == 0``); Python's ``//`` floors instead and would
    shift all January-March dates by a year.
    """
    q, r = divmod(a, b)
    if r != 0 and (a < 0) != (b < 0):
        q += 1
    return q


def _mod(a: int, b: int) -> int:
    return a - _div(a, b) * b


class JalaliMonth(Enum):
    """The twelve months of the Jalali calendar with Persian names."""

    FARVARDIN = 1
    ORDIBEHESHT = 2
    KHORDAD = 3
    TIR = 4
    MORDAD = 5
    SHAHRIVAR = 6
    MEHR = 7
    ABAN = 8
    AZAR = 9
    DEY = 10
    BAHMAN = 11
    ESFAND = 12

    @property
    def label_fa(self) -> str:
        return _MONTH_NAMES_FA[self.value]

    @classmethod
    def from_number(cls, month: int) -> JalaliMonth:
        try:
            return cls(month)
        except ValueError as exc:
            raise ValueError(f"invalid Jalali month: {month}") from exc


_MONTH_NAMES_FA = {
    1: "فروردین",
    2: "اردیبهشت",
    3: "خرداد",
    4: "تیر",
    5: "مرداد",
    6: "شهریور",
    7: "مهر",
    8: "آبان",
    9: "آذر",
    10: "دی",
    11: "بهمن",
    12: "اسفند",
}


@dataclass(frozen=True, order=True, slots=True)
class JalaliDate:
    """A Jalali calendar date (year, month, day)."""

    year: int
    month: int
    day: int

    def __post_init__(self) -> None:
        if not MIN_JALALI_YEAR <= self.year <= MAX_JALALI_YEAR:
            raise ValueError(f"Jalali year {self.year} outside supported range")
        if not 1 <= self.month <= 12:
            raise ValueError(f"invalid Jalali month: {self.month}")
        if not 1 <= self.day <= jalali_month_length(self.year, self.month):
            raise ValueError(f"invalid Jalali day: {self.year}/{self.month}/{self.day}")

    def format_fa(self, style: str = "long") -> str:
        """Format in Persian: «۱۲ آذر ۱۴۰۵» (long) or «۱۴۰۵/۰۹/۱۲» (numeric)."""
        from nasim.text_fa import to_persian_digits

        if style == "numeric":
            return to_persian_digits(f"{self.year:04d}/{self.month:02d}/{self.day:02d}")
        if style == "long":
            month_name = JalaliMonth.from_number(self.month).label_fa
            return to_persian_digits(f"{self.day} {month_name} {self.year}")
        raise ValueError(f"unknown style: {style!r}")

    def to_gregorian(self) -> date:
        return jalali_to_gregorian(self.year, self.month, self.day)


def _jal_cal(jy: int) -> tuple[int, int, int]:
    """Return (leap, gy, march) for a Jalali year.

    ``leap``: years since the last leap year (0 … 4) — ``0`` means ``jy``
    itself is leap (matching the reference algorithm's semantics).
    ``gy``: the Gregorian year whose March contains 1 Farvardin.
    ``march``: the Gregorian day of 1 Farvardin in March.
    """
    if not MIN_JALALI_YEAR <= jy <= MAX_JALALI_YEAR:
        raise ValueError(f"Jalali year {jy} outside supported range")
    gy = jy + 621
    leap_j = -14
    jump = 0
    jp = _BREAKS[0]
    for i in range(1, len(_BREAKS)):
        jm = _BREAKS[i]
        jump = jm - jp
        if jy < jm:
            break
        leap_j += _div(jump, 33) * 8 + _div(_mod(jump, 33), 4)
        jp = jm
    n = jy - jp
    leap_j += _div(n, 33) * 8 + _div(_mod(n, 33) + 3, 4)
    if _mod(jump, 33) == 4 and jump - n == 4:
        leap_j += 1
    leap_g = _div(gy, 4) - _div((_div(gy, 100) + 1) * 3, 4) - 150
    march = 20 + leap_j - leap_g
    if jump - n < 6:
        n = n - jump + _div(jump + 4, 33) * 33
    leap = _mod(_mod(n + 1, 33) - 1, 4)
    if leap == -1:
        leap = 4
    return leap, gy, march


def _g2d(gy: int, gm: int, gd: int) -> int:
    """Gregorian (y, m, d) -> Julian Day Number."""
    d = (
        _div((gy + _div(gm - 8, 6) + 100100) * 1461, 4)
        + _div(153 * _mod(gm + 9, 12) + 2, 5)
        + gd
        - 34840408
    )
    return d - _div(_div(gy + 100100 + _div(gm - 8, 6), 100) * 3, 4) + 752


def _d2g(jdn: int) -> tuple[int, int, int]:
    """Julian Day Number -> Gregorian (y, m, d)."""
    j = 4 * jdn + 139361631
    j = j + _div(_div(4 * jdn + 183187720, 146097) * 3, 4) * 4 - 3908
    i = _div(_mod(j, 1461), 4) * 5 + 308
    gd = _div(_mod(i, 153), 5) + 1
    gm = _mod(_div(i, 153), 12) + 1
    gy = _div(j, 1461) - 100100 + _div(8 - gm, 6)
    return gy, gm, gd


def _j2d(jy: int, jm: int, jd: int) -> int:
    """Jalali (y, m, d) -> Julian Day Number."""
    _leap, gy, march = _jal_cal(jy)
    return _g2d(gy, 3, march) + (jm - 1) * 31 - _div(jm, 7) * (jm - 7) + jd - 1


def _d2j(jdn: int) -> tuple[int, int, int]:
    """Julian Day Number -> Jalali (y, m, d)."""
    gy = _d2g(jdn)[0]
    jy = gy - 621
    # January through Nowruz in the last supported winter fall in the
    # next Gregorian year. Anchor those dates on the last valid Farvardin.
    if jy == MAX_JALALI_YEAR + 1:
        jy = MAX_JALALI_YEAR
    # ``leap`` counts years since the last leap year (0 = jy is leap), so
    # leap == 1 means the *previous* year was leap — the reference d2j uses
    # exactly this to stretch a date landing before 1 Farvardin.
    leap, anchor_year, march = _jal_cal(jy)
    jdn1f = _g2d(anchor_year, 3, march)
    k = jdn - jdn1f
    if jy == MAX_JALALI_YEAR and k >= (366 if leap == 0 else 365):
        raise ValueError("Jalali year outside supported range")
    if k >= 0:
        if k <= 185:
            return jy, 1 + _div(k, 31), _mod(k, 31) + 1
        k -= 186
    else:
        jy -= 1
        k += 179
        if leap == 1:
            k += 1
    return jy, 7 + _div(k, 30), _mod(k, 30) + 1


def is_jalali_leap(jy: int) -> bool:
    """True when ``jy`` is a leap Jalali year (Esfand has 30 days)."""
    return _jal_cal(jy)[0] == 0


def jalali_month_length(jy: int, jm: int) -> int:
    """Days in a Jalali month: months 1-6 → 31, 7-11 → 30, Esfand → 29/30."""
    if not 1 <= jm <= 12:
        raise ValueError(f"invalid Jalali month: {jm}")
    if jm <= 6:
        return 31
    if jm <= 11:
        return 30
    return 30 if is_jalali_leap(jy) else 29


def gregorian_to_jalali(value: date) -> JalaliDate:
    """Convert a Gregorian ``date`` to :class:`JalaliDate`."""
    year, month, day = _d2j(_g2d(value.year, value.month, value.day))
    return JalaliDate(year=year, month=month, day=day)


def jalali_to_gregorian(jy: int, jm: int, jd: int) -> date:
    """Convert Jalali (y, m, d) to a Gregorian ``date``."""
    # Use the same day/month validation as the value object. Julian-day
    # arithmetic alone would silently roll an invalid day into another month.
    value = JalaliDate(jy, jm, jd)
    gy, gm, gd = _d2g(_j2d(value.year, value.month, value.day))
    return date(gy, gm, gd)
