"""Tests for Persian text utilities (digits, normalization, formatters)."""

from __future__ import annotations

import pytest

from nasim.cities.normalize import normalize_fa as cities_normalize_fa  # re-export path
from nasim.text_fa import (
    format_temperature_fa,
    format_wind_fa,
    normalize_fa,
    to_english_digits,
    to_persian_digits,
)


class TestDigits:
    def test_to_persian(self) -> None:
        assert to_persian_digits("14:30 -> 8.4C") == "۱۴:۳۰ -> ۸.۴C"

    def test_to_english_persian(self) -> None:
        assert to_english_digits("۱۴۰۵/۰۹/۱۲") == "1405/09/12"

    def test_to_english_arabic(self) -> None:
        assert to_english_digits("٠١٢٣") == "0123"

    @pytest.mark.parametrize("digits", ["0123456789", "۰۱۲۳۴۵۶۷۸۹", "٠١٢٣٤٥٦٧٨٩", "۰١2۳٤5۶٧8٩"])
    def test_all_digits_reach_the_same_script(self, digits: str) -> None:
        assert to_english_digits(digits) == "0123456789"
        assert to_persian_digits(digits) == "۰۱۲۳۴۵۶۷۸۹"
        assert normalize_fa(digits) == "0123456789"

    def test_roundtrip(self) -> None:
        text = "temp 8, wind 14, uv 3"
        assert to_english_digits(to_persian_digits(text)) == text

    def test_mixed_text_untouched(self) -> None:
        assert to_persian_digits("تهران") == "تهران"
        assert to_english_digits("تهران") == "تهران"


class TestNormalize:
    def test_arabic_to_persian_letters(self) -> None:
        assert normalize_fa("شيراز") == normalize_fa("شیراز")
        assert normalize_fa("كرج") == normalize_fa("کرج")

    def test_zwnj_removed(self) -> None:
        assert normalize_fa("خرم\u200cآباد") == normalize_fa("خرمآباد")

    def test_tatweel_removed(self) -> None:
        assert normalize_fa("تهـــراني") == normalize_fa("تهرانی")

    def test_persian_and_arabic_digits(self) -> None:
        assert normalize_fa("۱۲۳") == "123"
        assert normalize_fa("٠١٢٣٤٥٦٧٨٩") == "0123456789"

    def test_copy_from_rtl_text_preserves_words_and_punctuation(self) -> None:
        pasted = "\u200fكيش\u200e ٩\u061c، ۱۲"
        assert normalize_fa(pasted) == "کیش 9، 12"
        assert normalize_fa(normalize_fa(pasted)) == normalize_fa(pasted)

    def test_whitespace_collapsed(self) -> None:
        assert normalize_fa("  bandar   abbas ") == "bandar abbas"

    def test_cities_reexport_is_same_function(self) -> None:
        assert cities_normalize_fa is normalize_fa


class TestFormatters:
    @pytest.mark.parametrize(
        ("celsius", "expected"),
        [
            (8.4, "۸٫۴ درجه"),
            (2.25, "۲٫۳ درجه"),
            (-2.25, "منفی ۲٫۳ درجه"),
            (12.95, "۱۳ درجه"),
            (-0.04, "۰ درجه"),
            (8.0, "۸ درجه"),
            (-3.2, "منفی ۳٫۲ درجه"),
            (0.0, "۰ درجه"),
        ],
    )
    def test_temperature(self, celsius: float, expected: str) -> None:
        assert format_temperature_fa(celsius) == expected

    def test_temperature_rounds_half_up(self) -> None:
        assert format_temperature_fa(31.55) == "۳۱٫۶ درجه"

    @pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
    def test_rejects_non_finite_temperatures(self, value: float) -> None:
        with pytest.raises(ValueError, match="finite"):
            format_temperature_fa(value)

    def test_wind(self) -> None:
        assert format_wind_fa(14.2) == "۱۴ کیلومتر بر ساعت"
        assert format_wind_fa(0.4) == "۰ کیلومتر بر ساعت"
