"""Tests for the Jalali calendar (known anchors + daily roundtrip)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from nasim.calendar_fa import (
    JalaliDate,
    JalaliMonth,
    gregorian_to_jalali,
    is_jalali_leap,
    jalali_month_length,
    jalali_to_gregorian,
    weekday_fa,
)


class TestKnownAnchors:
    """Official Nowruz dates (equinox + Tehran noon rule), all verified."""

    @pytest.mark.parametrize(
        ("gregorian", "jalali"),
        [
            (date(2024, 3, 20), (1403, 1, 1)),  # Nowruz 1403
            (date(2025, 3, 21), (1404, 1, 1)),  # Nowruz 1404
            (date(2026, 3, 21), (1405, 1, 1)),  # Nowruz 1405
            (date(2026, 12, 3), (1405, 9, 12)),  # today-ish anchor
            (date(2025, 3, 20), (1403, 12, 30)),  # 1403 is leap -> Esfand 30
            (date(2024, 12, 21), (1403, 10, 1)),  # Yalda night 1403
        ],
    )
    def test_gregorian_to_jalali(self, gregorian: date, jalali: tuple[int, int, int]) -> None:
        result = gregorian_to_jalali(gregorian)
        assert (result.year, result.month, result.day) == jalali

    @pytest.mark.parametrize(
        ("jalali", "gregorian"),
        [
            ((1403, 1, 1), date(2024, 3, 20)),
            ((1404, 1, 1), date(2025, 3, 21)),
            ((1405, 1, 1), date(2026, 3, 21)),
            ((1405, 9, 12), date(2026, 12, 3)),
            ((1403, 12, 30), date(2025, 3, 20)),
        ],
    )
    def test_jalali_to_gregorian(self, jalali: tuple[int, int, int], gregorian: date) -> None:
        assert jalali_to_gregorian(*jalali) == gregorian


class TestRoundtrip:
    def test_daily_roundtrip_21_years(self) -> None:
        # Every single day across two decades must survive g->j->g unchanged.
        current = date(2010, 1, 1)
        end = date(2030, 12, 31)
        while current <= end:
            jalali = gregorian_to_jalali(current)
            assert jalali.to_gregorian() == current
            current += timedelta(days=1)

    def test_jalali_roundtrip_via_jdn(self) -> None:
        from nasim.calendar_fa.jalali import _d2j, _g2d

        current = date(2010, 1, 1)
        end = date(2030, 12, 31)
        while current <= end:
            jdn = _g2d(current.year, current.month, current.day)
            assert _d2j(jdn)[:3] == (
                gregorian_to_jalali(current).year,
                gregorian_to_jalali(current).month,
                gregorian_to_jalali(current).day,
            )
            current += timedelta(days=90)  # quarterly sampling is enough here


class TestLeapAndMonthLength:
    @pytest.mark.parametrize(
        ("jy", "expected"),
        [(1399, True), (1403, True), (1408, True), (1404, False), (1405, False)],
    )
    def test_is_jalali_leap(self, jy: int, expected: bool) -> None:
        assert is_jalali_leap(jy) is expected

    def test_month_lengths(self) -> None:
        assert jalali_month_length(1405, 1) == 31
        assert jalali_month_length(1405, 6) == 31
        assert jalali_month_length(1405, 7) == 30
        assert jalali_month_length(1405, 11) == 30
        assert jalali_month_length(1405, 12) == 29  # 1405 not leap
        assert jalali_month_length(1403, 12) == 30  # 1403 leap

    def test_invalid_month_length_raises(self) -> None:
        with pytest.raises(ValueError, match="month"):
            jalali_month_length(1405, 13)

    def test_esfand_30_rejected_in_non_leap(self) -> None:
        with pytest.raises(ValueError, match="day"):
            JalaliDate(1405, 12, 30)


class TestNamesAndFormatting:
    def test_month_labels(self) -> None:
        assert JalaliMonth.FARVARDIN.label_fa == "فروردین"
        assert JalaliMonth.AZAR.label_fa == "آذر"
        assert JalaliMonth.ESFAND.label_fa == "اسفند"

    def test_weekday_names(self) -> None:
        assert weekday_fa(date(2026, 12, 3)) == "پنجشنبه"
        assert weekday_fa(date(2026, 12, 4)) == "جمعه"
        assert weekday_fa(date(2026, 12, 5)) == "شنبه"

    def test_format_fa_long(self) -> None:
        assert gregorian_to_jalali(date(2026, 12, 3)).format_fa() == "۱۲ آذر ۱۴۰۵"

    def test_format_fa_numeric(self) -> None:
        assert gregorian_to_jalali(date(2026, 12, 3)).format_fa(style="numeric") == "۱۴۰۵/۰۹/۱۲"

    def test_format_fa_unknown_style(self) -> None:
        with pytest.raises(ValueError, match="style"):
            gregorian_to_jalali(date(2026, 12, 3)).format_fa(style="iso")

    def test_out_of_range_year_rejected(self) -> None:
        with pytest.raises(ValueError, match="range"):
            JalaliDate(500, 1, 1)


@pytest.mark.parametrize("month,day", [(0, 1), (13, 1), (1, 0), (7, 31), (12, 30)])
def test_direct_conversion_rejects_invalid_dates(month: int, day: int) -> None:
    with pytest.raises(ValueError, match=r"month|day"):
        jalali_to_gregorian(1404, month, day)


def test_final_supported_year_includes_the_winter_months() -> None:
    from nasim.calendar_fa.jalali import MAX_JALALI_YEAR, MIN_JALALI_YEAR

    last = JalaliDate(MAX_JALALI_YEAR, 12, jalali_month_length(MAX_JALALI_YEAR, 12))
    first = JalaliDate(MIN_JALALI_YEAR, 1, 1)
    assert gregorian_to_jalali(last.to_gregorian()) == last
    assert gregorian_to_jalali(first.to_gregorian()) == first
    with pytest.raises(ValueError):
        gregorian_to_jalali(last.to_gregorian() + timedelta(days=1))
    with pytest.raises(ValueError):
        gregorian_to_jalali(first.to_gregorian() - timedelta(days=1))


def test_winter_of_1632_does_not_gain_a_day_at_gregorian_new_year() -> None:
    assert not is_jalali_leap(1632)
    assert gregorian_to_jalali(date(2254, 1, 1)) == JalaliDate(1632, 10, 11)
    assert jalali_to_gregorian(1632, 12, 29) + timedelta(days=1) == jalali_to_gregorian(1633, 1, 1)
