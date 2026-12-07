"""Unit tests for the composition tools (daily brief + city comparison)."""

from __future__ import annotations

import pytest
from fakes import MappingAirQualityProvider, MappingWeatherProvider
from nasim_mcp.context import city_repository, use_air_quality_provider, use_weather_provider
from nasim_mcp.tools.brief import _compare_cities, _get_daily_brief

_DAY = "2026-12-04"


@pytest.fixture(autouse=True)
def _offline_providers(monkeypatch: pytest.MonkeyPatch):
    """Point the context singletons at offline fakes for every test."""
    repo = city_repository()
    tehran = repo.get_by_name("تهران")
    shiraz = repo.get_by_name("شیراز")
    use_weather_provider(
        MappingWeatherProvider(
            {
                (tehran.lat, tehran.lon): {"temperature": 12.0, "weather_code": 0, "wind": 8.0},
                (shiraz.lat, shiraz.lon): {
                    "temperature": 20.0,
                    "weather_code": 65,
                    "wind": 45.0,
                    "precipitation": 4.0,
                },
            }
        )
    )
    use_air_quality_provider(
        MappingAirQualityProvider({(tehran.lat, tehran.lon): 42, (shiraz.lat, shiraz.lon): 150})
    )
    yield
    use_weather_provider(None)
    use_air_quality_provider(None)


class TestGetDailyBrief:
    def test_brief_sections(self) -> None:
        result = _get_daily_brief("تهران", "none", _DAY)
        assert result["شهر"] == "تهران"
        assert result["تاریخ"] == "جمعه ۱۳ آذر ۱۴۰۵"
        assert result["کیفیت_هوا"]["شاخص_AQI_آمریکا"] == 42
        assert result["تصمیم‌ها"][0]["پاسخ"] in {"بله", "با احتیاط", "نه"}
        assert result["شعر_روز"]["شماره_غزل"] >= 1
        assert "بریف صبحگاهی — تهران" in result["متن_بریف"]

    def test_sensitive_group(self) -> None:
        result = _get_daily_brief("تهران", "respiratory", _DAY)
        assert "بیماران تنفسی" in result["توصیه"]["گروه"]

    def test_invalid_group(self) -> None:
        with pytest.raises(ValueError, match="مقادیر مجاز"):
            _get_daily_brief("تهران", "astronaut", _DAY)

    def test_unknown_city(self) -> None:
        with pytest.raises(ValueError, match="جست‌وجوی فازی"):
            _get_daily_brief("ناشناخته‌آباد", "none", _DAY)

    def test_bad_day_format(self) -> None:
        with pytest.raises(ValueError, match="YYYY-MM-DD"):
            _get_daily_brief("تهران", "none", "04/12/2026")


class TestCompareCities:
    def test_winner_when_verdicts_differ(self) -> None:
        result = _compare_cities("تهران", "شیراز")
        assert result["شهر_اول"] == "تهران"
        assert result["شهر_دوم"] == "شیراز"
        assert result["اختلاف_دما_سلسیوس"] == -8.0
        assert result["اختلاف_AQI"] == 42 - 150
        assert result["نتیجه"] in {"تهران", "شیراز", "هر دو با احتیاط برای ورزش در فضای باز"}
        assert "مقایسه‌ی تهران ↔ شیراز" in result["متن_مقایسه"]

    def test_same_city_rejected(self) -> None:
        with pytest.raises(ValueError, match="متفاوت"):
            _compare_cities("تهران", " تهران ")

    def test_unknown_city_rejected(self) -> None:
        with pytest.raises(ValueError, match="جست‌وجوی فازی"):
            _compare_cities("ناشناخته‌آباد", "شیراز")


class _Down:
    name = "fixture"

    def get_air_quality(self, lat: float, lon: float):
        from nasim.errors import ProviderError

        raise ProviderError("fixture outage")


def test_brief_and_comparison_tools_mark_unavailable_air_quality_as_null() -> None:
    use_air_quality_provider(_Down())
    brief = _get_daily_brief("تهران", "heart", _DAY)
    assert brief["توصیه"] is None
    assert brief["کیفیت_هوا"] == {"شاخص_AQI_آمریکا": None, "دسته": None, "برآورد_مدل": None}
    comparison = _compare_cities("تهران", "شیراز")
    assert comparison["اختلاف_AQI"] is None
    assert all(side["شاخص_AQI_آمریکا"] is None for side in comparison["جزئیات"])
