"""Tests for the daily-brief composition API (offline, deterministic)."""

from __future__ import annotations

from datetime import date

import pytest
from providers import ParameterAirQualityProvider, ParameterWeatherProvider

from nasim.aqi import SensitiveGroup
from nasim.brief import build_daily_brief, format_daily_brief_fa
from nasim.cities import get_default_repository
from nasim.decision import Activity, Verdict
from nasim.poetry import PoetryRepository
from nasim.weather.open_meteo import OpenMeteoWeatherProvider  # noqa: F401 (protocol check below)

_DAY = date(2026, 12, 4)
_CITIES = get_default_repository()
_TEHRAN = (_CITIES.get_by_name("تهران").lat, _CITIES.get_by_name("تهران").lon)


def make_brief(group: SensitiveGroup = SensitiveGroup.NONE, **weather_spec: float | int):
    cities = get_default_repository()
    weather = ParameterWeatherProvider(
        {_TEHRAN: {"temperature": 12.0, "weather_code": 0, "wind": 8.0}}
    )
    air = ParameterAirQualityProvider({_TEHRAN: 42})
    poetry = PoetryRepository.from_package_data()
    return build_daily_brief(
        "تهران",
        cities=cities,
        weather=weather,
        air=air,
        poetry=poetry,
        group=group,
        day=_DAY,
    )


class TestBuildDailyBrief:
    def test_fields_are_coherent(self) -> None:
        brief = make_brief()
        assert brief.city.name_fa == "تهران"
        assert brief.date_fa == "۱۳ آذر ۱۴۰۵"
        assert brief.weekday_fa == "جمعه"
        assert brief.day == _DAY
        assert brief.current.temperature_c == 12.0
        assert brief.air_quality.aqi_us == 42
        assert len(brief.recommendations) == 1
        assert brief.recommendations[0].verdict is Verdict.YES
        assert brief.poem.poem.id >= 1

    def test_poem_is_deterministic_per_day(self) -> None:
        assert make_brief().poem.poem.id == make_brief().poem.poem.id

    def test_sensitive_group_flows_into_advice(self) -> None:
        brief = make_brief(group=SensitiveGroup.RESPIRATORY)
        assert brief.advice.group is SensitiveGroup.RESPIRATORY

    def test_extra_activities_append_recommendations(self) -> None:
        cities = get_default_repository()
        brief = build_daily_brief(
            "تهران",
            cities=cities,
            weather=ParameterWeatherProvider({_TEHRAN: {"temperature": 20.0}}),
            air=ParameterAirQualityProvider({_TEHRAN: 42}),
            poetry=PoetryRepository.from_package_data(),
            activities=(Activity.OUTDOOR_EXERCISE, Activity.PICNIC),
            day=_DAY,
        )
        assert [r.activity for r in brief.recommendations] == [
            Activity.OUTDOOR_EXERCISE,
            Activity.PICNIC,
        ]

    def test_unknown_city_is_rejected(self) -> None:
        cities = get_default_repository()
        with pytest.raises(ValueError, match="جست‌وجوی فازی"):
            build_daily_brief(
                "ناشناخته‌آباد",
                cities=cities,
                weather=ParameterWeatherProvider({}),
                air=ParameterAirQualityProvider({}),
                poetry=PoetryRepository.from_package_data(),
                day=_DAY,
            )

    def test_providers_receive_city_coordinates(self) -> None:
        cities = get_default_repository()
        weather = ParameterWeatherProvider({_TEHRAN: {}})
        air = ParameterAirQualityProvider({_TEHRAN: 42})
        build_daily_brief(
            "تهران",
            cities=cities,
            weather=weather,
            air=air,
            poetry=PoetryRepository.from_package_data(),
            day=_DAY,
        )
        city = cities.get_by_name("تهران")
        assert weather.calls == [(city.lat, city.lon)]
        assert air.calls == [(city.lat, city.lon)]


class TestFormatDailyBrief:
    def test_renders_all_sections(self) -> None:
        text = format_daily_brief_fa(make_brief())
        assert "بریف صبحگاهی — تهران · جمعه ۱۳ آذر ۱۴۰۵" in text
        assert "هوای الان: صاف، ۱۲ درجه" in text
        assert "کیفیت هوا: شاخص ۴۲ — خوب (برآورد مدل، نه ایستگاه زمینی)" in text
        assert "توصیه (عموم افراد)" in text
        assert "ورزش در فضای باز: بله" in text
        assert "شعر روز — غزل" in text
        assert "پیش‌بینی مدل" in text

    def test_dominant_pollutant_line(self) -> None:
        text = format_daily_brief_fa(make_brief())
        assert "آلاینده‌ی غالب" in text

    def test_respiratory_group_label(self) -> None:
        text = format_daily_brief_fa(make_brief(group=SensitiveGroup.RESPIRATORY))
        assert "توصیه (بیماران تنفسی (مثل آسم))" in text

    def test_no_emoji_or_ascii_art(self) -> None:
        text = format_daily_brief_fa(make_brief())
        assert not any(ord(ch) > 0x2FFF and ord(ch) < 0x1F600 for ch in text)
