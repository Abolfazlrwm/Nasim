"""Tests for the decision engine (synthetic forecasts, no network)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from nasim.decision import Activity, Recommendation, Verdict, should_i, what_to_wear
from nasim.weather.models import (
    CurrentWeather,
    DailyForecast,
    WeatherForecast,
    condition_from_wmo,
)


def make_forecast(
    *,
    temperature: float = 20.0,
    apparent: float | None = None,
    precipitation: float = 0.0,
    weather_code: int = 0,
    wind: float = 8.0,
    humidity: float = 40.0,
    cloud: float = 10.0,
    precip_sum: float = 0.0,
    pop: float | None = 0.0,
    uv: float | None = 4.0,
) -> WeatherForecast:
    """Build a synthetic forecast with today only."""
    current = CurrentWeather(
        time="2026-12-03T14:00",
        temperature_c=temperature,
        apparent_temperature_c=apparent if apparent is not None else temperature - 2,
        humidity_pct=humidity,
        wind_kmh=wind,
        wind_direction_deg=270,
        cloud_cover_pct=cloud,
        precipitation_mm=precipitation,
        weather_code=weather_code,
        condition=condition_from_wmo(weather_code),
        is_day=True,
    )
    daily = DailyForecast(
        date="2026-12-03",
        weather_code=weather_code,
        condition=condition_from_wmo(weather_code),
        temperature_max_c=temperature + 3,
        temperature_min_c=temperature - 6,
        precipitation_sum_mm=precip_sum,
        precipitation_probability_pct=pop,
        wind_max_kmh=wind + 5,
        sunrise=None,
        sunset=None,
        uv_index_max=uv,
    )
    return WeatherForecast(
        lat=35.7,
        lon=51.4,
        timezone="Asia/Tehran",
        current=current,
        daily=[daily],
        provider="test",
        fetched_at="2026-12-03T10:30:00Z",  # type: ignore[arg-type]
    )


class TestShouldI:
    def test_perfect_day_all_yes(self) -> None:
        forecast = make_forecast()
        for activity in Activity:
            rec = should_i(forecast, activity)
            assert rec.verdict is Verdict.YES, (activity, rec.reasons_fa)
            assert rec.reasons_fa == []

    def test_rain_blocks_outdoor_exercise(self) -> None:
        forecast = make_forecast(precipitation=1.2, weather_code=61)
        rec = should_i(forecast, Activity.OUTDOOR_EXERCISE)
        assert rec.verdict is Verdict.NO
        assert any("بارش" in r for r in rec.reasons_fa)

    def test_storm_is_hard_no_even_cold(self) -> None:
        forecast = make_forecast(weather_code=95)
        assert should_i(forecast, Activity.PICNIC).verdict is Verdict.NO
        assert should_i(forecast, Activity.WINDOW_OPENING).verdict is Verdict.NO

    def test_heat_caution_for_exercise(self) -> None:
        forecast = make_forecast(temperature=34, apparent=33)
        rec = should_i(forecast, Activity.OUTDOOR_EXERCISE)
        assert rec.verdict is Verdict.CAUTION
        assert any("گرم" in r for r in rec.reasons_fa)

    def test_heatwave_hard_no(self) -> None:
        forecast = make_forecast(temperature=38, apparent=40)
        assert should_i(forecast, Activity.OUTDOOR_EXERCISE).verdict is Verdict.NO

    def test_extreme_cold_hard_no(self) -> None:
        forecast = make_forecast(temperature=-8, apparent=-10)
        assert should_i(forecast, Activity.OUTDOOR_EXERCISE).verdict is Verdict.NO

    def test_laundry_vs_rain_probability(self) -> None:
        ok = should_i(make_forecast(pop=20), Activity.LAUNDRY_DRYING)
        risky = should_i(make_forecast(pop=60), Activity.LAUNDRY_DRYING)
        wet = should_i(make_forecast(pop=80), Activity.LAUNDRY_DRYING)
        assert ok.verdict is Verdict.YES
        assert risky.verdict is Verdict.CAUTION
        assert wet.verdict is Verdict.NO

    def test_humid_day_laundry_caution(self) -> None:
        rec = should_i(make_forecast(humidity=85), Activity.LAUNDRY_DRYING)
        assert rec.verdict is Verdict.CAUTION
        assert any("رطوبت" in r for r in rec.reasons_fa)

    def test_carwash_vs_rain(self) -> None:
        assert should_i(make_forecast(pop=10), Activity.CAR_WASH).verdict is Verdict.YES
        assert should_i(make_forecast(pop=45), Activity.CAR_WASH).verdict is Verdict.CAUTION
        assert should_i(make_forecast(pop=80), Activity.CAR_WASH).verdict is Verdict.NO

    def test_window_cold(self) -> None:
        rec = should_i(make_forecast(temperature=3), Activity.WINDOW_OPENING)
        assert rec.verdict is Verdict.CAUTION
        assert any("سرد" in r for r in rec.reasons_fa)

    def test_recommendation_is_typed(self) -> None:
        rec = should_i(make_forecast(), Activity.PICNIC)
        assert isinstance(rec, Recommendation)
        assert rec.activity is Activity.PICNIC

    def test_verdict_labels_fa(self) -> None:
        assert Verdict.YES.label_fa == "بله"
        assert Verdict.CAUTION.label_fa == "با احتیاط"
        assert Verdict.NO.label_fa == "نه"

    def test_unknown_activity_rejected(self) -> None:
        # Activity values outside the enum can not reach should_i via typing,
        # but the engine still guards against programmer error.
        with pytest.raises(ValueError):
            should_i(make_forecast(), "rocket_launch")  # type: ignore[arg-type]

    def test_no_daily_still_works(self) -> None:
        forecast = make_forecast()
        forecast = forecast.model_copy(update={"daily": []})
        assert should_i(forecast, Activity.CAR_WASH).verdict is Verdict.YES


class TestWhatToWear:
    def test_hot_day(self) -> None:
        suggestions = what_to_wear(make_forecast(temperature=33, apparent=35, uv=8))
        assert any("نخی" in s for s in suggestions)
        assert any("ضدآفتاب" in s for s in suggestions)

    def test_cold_day(self) -> None:
        suggestions = what_to_wear(make_forecast(temperature=4, apparent=1))
        assert any("پالتو" in s for s in suggestions)

    def test_freezing_day(self) -> None:
        suggestions = what_to_wear(make_forecast(temperature=-4, apparent=-6))
        assert any("دستکش" in s for s in suggestions)

    def test_rainy_day_umbrella(self) -> None:
        suggestions = what_to_wear(make_forecast(weather_code=61, precip_sum=3.0))
        assert any("چتر" in s for s in suggestions)

    def test_windy_day_windbreaker(self) -> None:
        suggestions = what_to_wear(make_forecast(wind=30))
        assert any("بادگیر" in s for s in suggestions)

    def test_mild_day_minimal(self) -> None:
        suggestions = what_to_wear(make_forecast(temperature=24, apparent=23, uv=5))
        assert suggestions == ["لباس سبک و راحت مناسب است"]


class TestModelGuards:
    def test_negative_precipitation_rejected(self) -> None:
        with pytest.raises(ValidationError):
            make_forecast(precipitation=-1.0)
