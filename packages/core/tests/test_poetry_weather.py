"""Tests for weather → poem mapping (signals, moods, determinism)."""

from __future__ import annotations

from datetime import date

import pytest

from nasim.poetry import Mood, PoetryRepository, weather_poem
from nasim.poetry.weather import _weather_signal
from nasim.weather.models import condition_from_wmo


@pytest.fixture(scope="module")
def bundled() -> PoetryRepository:
    return PoetryRepository.from_package_data()


def forecast(
    weather_code: int = 0,
    *,
    temperature: float = 20.0,
    wind: float = 8.0,
    cloud: float = 10.0,
    precipitation: float = 0.0,
    is_day: bool = True,
):
    from nasim.weather.models import CurrentWeather, DailyForecast, WeatherForecast

    current = CurrentWeather(
        time="2026-12-04T14:00",
        temperature_c=temperature,
        apparent_temperature_c=temperature - 2,
        humidity_pct=40.0,
        wind_kmh=wind,
        wind_direction_deg=270,
        cloud_cover_pct=cloud,
        precipitation_mm=precipitation,
        weather_code=weather_code,
        condition=condition_from_wmo(weather_code),
        is_day=is_day,
    )
    daily = DailyForecast(
        date="2026-12-04",
        weather_code=weather_code,
        condition=condition_from_wmo(weather_code),
        temperature_max_c=temperature + 3,
        temperature_min_c=temperature - 6,
        precipitation_sum_mm=precipitation,
        precipitation_probability_pct=10.0,
        wind_max_kmh=wind + 5,
        sunrise=None,
        sunset=None,
        uv_index_max=4.0,
    )
    return WeatherForecast(
        lat=35.7,
        lon=51.4,
        timezone="Asia/Tehran",
        current=current,
        daily=[daily],
        provider="test",
        fetched_at="2026-12-04T10:30:00Z",  # type: ignore[arg-type]
    )


class TestSignalMapping:
    @pytest.mark.parametrize(
        ("expected", "kwargs"),
        [
            ("storm", {"weather_code": 95}),
            ("snow", {"weather_code": 71}),
            ("rain", {"weather_code": 61}),
            ("drizzle-as-rain", {"weather_code": 51}),
            ("heat", {"temperature": 35}),
            ("wind", {"wind": 30}),
            ("cloudy", {"cloud": 85}),
            ("clear-day", {"weather_code": 0}),
            ("clear-night", {"weather_code": 0, "is_day": False}),
        ],
    )
    def test_signal(self, expected: str, kwargs: dict) -> None:
        fc = forecast(**kwargs)
        signal = expected.replace("drizzle-as-rain", "rain")
        assert _weather_signal(fc) == signal

    def test_storm_beats_all(self) -> None:
        fc = forecast(weather_code=95, temperature=40, wind=60)
        assert _weather_signal(fc) == "storm"

    def test_snow_beats_rain_order(self) -> None:
        assert _weather_signal(forecast(weather_code=73)) == "snow"

    def test_clear_night(self) -> None:
        assert _weather_signal(forecast(is_day=False)) == "clear-night"


class TestWeatherPoem:
    def test_basic_fields(self, bundled: PoetryRepository) -> None:
        result = weather_poem(bundled, forecast(weather_code=61), day=date(2026, 12, 4))
        assert result.weather_signal == "rain"
        assert "باران" in result.reason_fa
        assert result.mood in Mood
        assert result.date_fa == "۱۳ آذر ۱۴۰۵"
        assert result.matla_fa

    def test_deterministic(self, bundled: PoetryRepository) -> None:
        fc = forecast()
        a = weather_poem(bundled, fc, day=date(2026, 12, 4))
        b = weather_poem(bundled, fc, day=date(2026, 12, 4))
        assert a.poem.id == b.poem.id

    def test_different_signals_pick_different_pools(self, bundled: PoetryRepository) -> None:
        # rain (NATURE/HOPE pool) vs storm (MYSTICISM pool) must stay plausible
        rain = weather_poem(bundled, forecast(weather_code=61), day=date(2026, 12, 4))
        storm = weather_poem(bundled, forecast(weather_code=95), day=date(2026, 12, 4))
        assert rain.poem.id != storm.poem.id

    def test_all_signals_work(self, bundled: PoetryRepository) -> None:
        fcs = [
            forecast(weather_code=95),
            forecast(weather_code=71),
            forecast(weather_code=61),
            forecast(temperature=35),
            forecast(wind=30),
            forecast(cloud=85),
            forecast(),
            forecast(is_day=False),
        ]
        for fc in fcs:
            result = weather_poem(bundled, fc, day=date(2026, 12, 4))
            assert 1 <= result.poem.id <= 495
            assert result.reason_fa
