"""Tests for the city-comparison API (offline, deterministic)."""

from __future__ import annotations

import pytest
from providers import ParameterAirQualityProvider, ParameterWeatherProvider

from nasim.cities import get_default_repository
from nasim.decision import Verdict, compare_cities, format_comparison_fa
from nasim.poetry import PoetryRepository  # noqa: F401 (unused; keeps import parity)

_CITIES = get_default_repository()
_TEHRAN = (_CITIES.get_by_name("تهران").lat, _CITIES.get_by_name("تهران").lon)
_SHIRAZ = (_CITIES.get_by_name("شیراز").lat, _CITIES.get_by_name("شیراز").lon)


def make_comparison(**tehran_spec):
    cities = get_default_repository()
    weather = ParameterWeatherProvider(
        {
            _TEHRAN: {"temperature": 12.0, "weather_code": 0, "wind": 8.0, **tehran_spec},
            _SHIRAZ: {"temperature": 20.0, "weather_code": 65, "wind": 45.0, "precipitation": 4.0},
        }
    )
    air = ParameterAirQualityProvider({_TEHRAN: 42, _SHIRAZ: 150})
    return compare_cities("تهران", "شیراز", cities=cities, weather=weather, air=air)


class TestCompareCities:
    def test_verdict_difference_picks_better_city(self) -> None:
        comparison = make_comparison()
        assert comparison.city_a.recommendation.verdict is Verdict.YES
        assert comparison.city_b.recommendation.verdict is not Verdict.YES
        assert comparison.better_city_fa == "تهران"

    def test_temperature_delta_sign_and_value(self) -> None:
        comparison = make_comparison()
        assert comparison.temperature_delta_c == -8.0  # Tehran 12 vs Shiraz 20

    def test_aqi_delta_sign_and_value(self) -> None:
        comparison = make_comparison()
        assert comparison.aqi_delta == 42 - 150  # positive = a more polluted

    def test_tie_produces_no_winner_text(self) -> None:
        cities = get_default_repository()
        weather = ParameterWeatherProvider(
            {_TEHRAN: {"temperature": 20.0}, _SHIRAZ: {"temperature": 20.0}}
        )
        air = ParameterAirQualityProvider({_TEHRAN: 42, _SHIRAZ: 42})
        comparison = compare_cities("تهران", "شیراز", cities=cities, weather=weather, air=air)
        assert comparison.better_city_fa == "هر دو برای ورزش در فضای باز مناسب‌اند"

    def test_same_city_is_rejected(self) -> None:
        cities = get_default_repository()
        with pytest.raises(ValueError, match="متفاوت"):
            compare_cities(
                "تهران",
                " تهران ",
                cities=cities,
                weather=ParameterWeatherProvider({_TEHRAN: {}}),
                air=ParameterAirQualityProvider({_TEHRAN: 42}),
            )

    def test_unknown_city_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="جست‌وجوی فازی"):
            compare_cities(
                "ناشناخته‌آباد",
                "شیراز",
                cities=get_default_repository(),
                weather=ParameterWeatherProvider({_SHIRAZ: {}}),
                air=ParameterAirQualityProvider({_SHIRAZ: 42}),
            )


class TestFormatComparison:
    def test_renders_both_sides_and_verdict(self) -> None:
        text = format_comparison_fa(make_comparison())
        assert "مقایسه‌ی تهران ↔ شیراز" in text
        assert "تهران: صاف، ۱۲ درجه · شاخص ۴۲ — خوب (برآورد مدل)" in text
        assert "ورزش در فضای باز" in text
        assert "نتیجه برای ورزش در فضای باز: تهران" in text

    def test_temperature_and_aqi_deltas_in_words(self) -> None:
        text = format_comparison_fa(make_comparison())
        assert "شیراز ۸ درجه گرم‌تر از تهران" in text
        assert "هوای تهران ۱۰۸ واحد تمیزتر از شیراز است" in text

    def test_zero_deltas_wording(self) -> None:
        cities = get_default_repository()
        weather = ParameterWeatherProvider(
            {_TEHRAN: {"temperature": 20.0}, _SHIRAZ: {"temperature": 20.0}}
        )
        air = ParameterAirQualityProvider({_TEHRAN: 42, _SHIRAZ: 42})
        text = format_comparison_fa(
            compare_cities("تهران", "شیراز", cities=cities, weather=weather, air=air)
        )
        assert "هم‌دمایند" in text
        assert "شاخص هر دو برابر است" in text
