"""Unit tests for NASIM MCP tool implementations (offline, no protocol)."""

from __future__ import annotations

import pytest
from fakes import FakeAirQualityProvider, FakeWeatherProvider
from nasim_mcp.tools.calendar import _to_gregorian, _to_jalali
from nasim_mcp.tools.cities import _get_city, _search_cities
from nasim_mcp.tools.conditions import _get_air_advice, _get_air_quality, _get_weather
from nasim_mcp.tools.decision import _should_i, _what_to_wear
from nasim_mcp.tools.poetry import (
    _fal_hafez,
    _get_poem,
    _poem_of_the_day,
    _search_poems,
    _weather_poem,
)


class TestCities:
    def test_search_finds_tehran(self) -> None:
        results = _search_cities("تهران", 5)
        assert results
        assert results[0]["شهر"] == "تهران"
        assert results[0]["استان"] == "تهران"

    def test_search_tolerates_english(self) -> None:
        assert any(r["شهر"] == "شیراز" for r in _search_cities("Shiraz", 5))

    def test_get_city_exact(self) -> None:
        city = _get_city("تبریز")
        assert city["استان"] == "آذربایجان شرقی"
        assert city["جمعیت"] > 1_000_000

    def test_get_city_unknown_is_helpful(self) -> None:
        with pytest.raises(ValueError, match="search_cities"):
            _get_city("ناشناخته‌آباد")


class TestCalendar:
    def test_to_jalali_known_anchor(self) -> None:
        result = _to_jalali("2026-12-04")
        assert result["شمسی"] == "۱۳ آذر ۱۴۰۵"
        assert result["شمسی_با_ارقام_لاتین"] == "1405-09-13"
        assert result["روز_هفته"] == "جمعه"

    def test_to_jalali_bad_format(self) -> None:
        with pytest.raises(ValueError, match="YYYY-MM-DD"):
            _to_jalali("04/12/2026")

    def test_round_trip(self) -> None:
        result = _to_gregorian(1405, 9, 13)
        assert result["میلادی"] == "2026-12-04"
        assert result["بازبینی_شمسی"] == "۱۳ آذر ۱۴۰۵"

    def test_invalid_jalali_date(self) -> None:
        with pytest.raises(ValueError, match="نامعتبر"):
            _to_gregorian(1405, 12, 31)  # Esfand in a non-leap year


class TestPoetry:
    def test_fal_deterministic_with_fields(self) -> None:
        a = _fal_hafez(seed="test-user")
        b = _fal_hafez(seed="test-user")
        assert a["شماره_غزل"] == b["شماره_غزل"]
        assert a["تفسیر"] and a["سلب_مسئولیت"]
        assert "فال حافظ" in a["متن_آماده_ارسال"]

    def test_search_poems(self) -> None:
        hits = _search_poems("الا یا ایها الساقی", 3)
        assert hits
        assert hits[0]["شماره_غزل"] == 1
        assert "الساقی" in hits[0]["بیت"]

    def test_potd(self) -> None:
        result = _poem_of_the_day()
        assert result["شماره_غزل"] >= 1
        assert result["متن_کامل"].count(" / ") >= 1

    def test_get_poem_full_text(self) -> None:
        poem = _get_poem(1)
        assert poem["تعداد_بیت"] >= 1
        assert "الساقی" in poem["متن_کامل"]

    def test_get_poem_out_of_range(self) -> None:
        with pytest.raises(ValueError, match="495"):
            _get_poem(500)

    def test_weather_poem_with_fake(self) -> None:
        result = _weather_poem("تهران", provider=FakeWeatherProvider())
        assert result["شهر"] == "تهران"
        assert result["وضعیت_هوا"] == "clear-day"
        assert "آفتابی" in result["دلیل_انتخاب"]


class TestWeather:
    def test_get_weather_with_fake(self) -> None:
        provider = FakeWeatherProvider(temperature=31.0, weather_code=61)
        result = _get_weather("تهران", 1, provider=provider)
        assert result["شرایط_فعلی"]["وضعیت"] == "بارانی"
        assert result["شرایط_فعلی"]["دما_سلسیوس"] == 31.0
        assert result["پیش‌بینی_روزانه"][0]["تاریخ_جلالی"]
        assert "برآورد مدل" in result["هشدار"] or "پیش‌بینی مدل" in result["هشدار"]
        assert provider.calls[0][2] == 1  # days passed through to the provider

    def test_weather_calls_provider_with_city_coordinates(self) -> None:
        provider = FakeWeatherProvider()
        _get_weather("شیراز", 3, provider=provider)
        lat, lon, days = provider.calls[0]
        assert days == 3
        shiraz = _get_city("شیراز")
        assert (lat, lon) == (shiraz["عرض_جغرافیایی"], shiraz["طول_جغرافیایی"])


class TestAirQuality:
    def test_get_air_quality_with_fake(self) -> None:
        result = _get_air_quality("تهران", provider=FakeAirQualityProvider(42))
        assert result["شاخص_AQI_آمریکا"] == 42
        assert result["برآورد_مدل"] is True
        assert result["آلاینده_غالب"] is not None
        assert "ایستگاه" in result["هشدار"]

    def test_advice_for_sensitive_group(self) -> None:
        result = _get_air_advice("تهران", "respiratory", provider=FakeAirQualityProvider(170))
        assert result["شاخص_AQI_آمریکا"] == 170
        assert result["سلب_مسئولیت"]

    def test_advice_rejects_unknown_group(self) -> None:
        with pytest.raises(ValueError, match="مقادیر مجاز"):
            _get_air_advice("تهران", "astronaut", provider=FakeAirQualityProvider())


class TestDecision:
    def test_should_i_perfect_day(self) -> None:
        result = _should_i("تهران", "outdoor_exercise", provider=FakeWeatherProvider())
        assert result["پاسخ"] in {"بله", "با احتیاط", "نه"}
        assert result["فعالیت"] == "ورزش در فضای باز"

    def test_should_i_rejects_unknown_activity(self) -> None:
        with pytest.raises(ValueError, match="مقادیر مجاز"):
            _should_i("تهران", "skiing", provider=FakeWeatherProvider())

    def test_what_to_wear(self) -> None:
        result = _what_to_wear("تبریز", provider=FakeWeatherProvider(temperature=5.0))
        assert result["دما_سلسیوس"] == 5.0
        assert result["پیشنهاد_پوشش"]
