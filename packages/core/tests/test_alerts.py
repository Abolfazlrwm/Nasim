"""Tests for the alert engine — pure, offline, threshold-driven."""

from __future__ import annotations

from nasim.alerts import (
    ALERTS_DISCLAIMER_FA,
    Alert,
    AlertKind,
    AlertSeverity,
    AlertThresholds,
    evaluate_alerts,
)
from nasim.aqi.advice import SensitiveGroup
from nasim.aqi.categories import category_for_aqi
from nasim.aqi.models import AirQuality
from nasim.weather.models import (
    CurrentWeather,
    DailyForecast,
    condition_from_wmo,
)

_WMO_CLEAR = 0
_WMO_THUNDER = 95
_WMO_SNOW = 71
_WMO_FOG = 45


def _current(
    *,
    apparent: float = 20.0,
    wind: float = 10.0,
    code: int = _WMO_CLEAR,
) -> CurrentWeather:
    return CurrentWeather(
        time="2026-12-04T14:00",
        temperature_c=apparent - 2,
        apparent_temperature_c=apparent,
        humidity_pct=30.0,
        wind_kmh=wind,
        wind_direction_deg=270,
        cloud_cover_pct=10.0,
        precipitation_mm=0.0,
        weather_code=code,
        condition=condition_from_wmo(code),
        is_day=True,
    )


def _daily(
    *,
    uv: float | None = 4.0,
    rain: float | None = 0.0,
    code: int = _WMO_CLEAR,
) -> DailyForecast:
    return DailyForecast(
        date="2026-12-04",
        weather_code=code,
        condition=condition_from_wmo(code),
        temperature_max_c=25.0,
        temperature_min_c=12.0,
        precipitation_sum_mm=rain,
        wind_max_kmh=12.0,
        uv_index_max=uv,
    )


def _air(aqi: int) -> AirQuality:
    return AirQuality(
        lat=35.7,
        lon=51.4,
        time="2026-12-04T14:00",
        aqi_us=aqi,
        category=category_for_aqi(aqi),
        dominant_pollutant=None,
        provider="fake",
    )


def _kinds(alerts: list[Alert]) -> set[AlertKind]:
    return {alert.kind for alert in alerts}


class TestCalm:
    def test_mild_conditions_raise_no_alert(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(), _air(40))
        assert alerts == []

    def test_missing_daily_and_air_skip_rules(self) -> None:
        assert evaluate_alerts(_current()) == []


class TestAirQuality:
    def test_unhealthy_air_warns_everyone(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(), _air(160))
        assert _kinds(alerts) == {AlertKind.AIR_QUALITY}
        assert alerts[0].severity == AlertSeverity.WARNING
        assert "۱۶۰" in alerts[0].message_fa

    def test_very_unhealthy_is_danger(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(), _air(210))
        assert alerts[0].severity == AlertSeverity.DANGER

    def test_hazardous_is_danger(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(), _air(310))
        assert alerts[0].severity == AlertSeverity.DANGER

    def test_usg_ignored_for_general_public(self) -> None:
        assert evaluate_alerts(_current(), _daily(), _air(110)) == []

    def test_usg_caution_for_sensitive_groups(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(), _air(110), group=SensitiveGroup.ELDERLY)
        assert _kinds(alerts) == {AlertKind.AIR_QUALITY}
        assert alerts[0].severity == AlertSeverity.CAUTION
        assert "سالمندان" in alerts[0].message_fa

    def test_missing_aqi_value(self) -> None:
        air = AirQuality(lat=35.7, lon=51.4, time="2026-12-04T14:00", provider="fake")
        assert evaluate_alerts(_current(), _daily(), air) == []


class TestHeatCold:
    def test_heat_caution_threshold(self) -> None:
        alerts = evaluate_alerts(_current(apparent=41), _daily())
        assert _kinds(alerts) == {AlertKind.HEAT}
        assert alerts[0].severity == AlertSeverity.WARNING

    def test_heat_danger_threshold(self) -> None:
        alerts = evaluate_alerts(_current(apparent=46), _daily())
        assert alerts[0].severity == AlertSeverity.DANGER

    def test_cold_caution_threshold(self) -> None:
        alerts = evaluate_alerts(_current(apparent=-6), _daily())
        assert _kinds(alerts) == {AlertKind.COLD}
        assert alerts[0].severity == AlertSeverity.WARNING

    def test_cold_danger_threshold(self) -> None:
        alerts = evaluate_alerts(_current(apparent=-16), _daily())
        assert alerts[0].severity == AlertSeverity.DANGER


class TestWind:
    def test_wind_caution(self) -> None:
        alerts = evaluate_alerts(_current(wind=55), _daily())
        assert _kinds(alerts) == {AlertKind.WIND}
        assert alerts[0].severity == AlertSeverity.WARNING

    def test_wind_danger(self) -> None:
        alerts = evaluate_alerts(_current(wind=75), _daily())
        assert alerts[0].severity == AlertSeverity.DANGER


class TestUvAndRain:
    def test_uv_very_high(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(uv=9))
        assert _kinds(alerts) == {AlertKind.UV}
        assert alerts[0].severity == AlertSeverity.WARNING

    def test_uv_extreme(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(uv=12))
        assert alerts[0].severity == AlertSeverity.DANGER

    def test_uv_missing_is_skipped(self) -> None:
        assert evaluate_alerts(_current(), _daily(uv=None)) == []

    def test_heavy_rain_caution(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(rain=25))
        assert _kinds(alerts) == {AlertKind.HEAVY_RAIN}
        assert alerts[0].severity == AlertSeverity.CAUTION

    def test_extreme_rain_warns(self) -> None:
        alerts = evaluate_alerts(_current(), _daily(rain=55))
        assert alerts[0].severity == AlertSeverity.WARNING


class TestConditions:
    def test_thunderstorm_warns(self) -> None:
        alerts = evaluate_alerts(_current(code=_WMO_THUNDER), _daily(code=_WMO_THUNDER))
        assert AlertKind.THUNDERSTORM in _kinds(alerts)

    def test_snow_caution(self) -> None:
        alerts = evaluate_alerts(_current(code=_WMO_SNOW), _daily())
        assert AlertKind.SNOW in _kinds(alerts)
        assert alerts[0].severity == AlertSeverity.CAUTION

    def test_fog_caution(self) -> None:
        alerts = evaluate_alerts(_current(code=_WMO_FOG), _daily())
        assert AlertKind.FOG in _kinds(alerts)


class TestOrderingAndConfig:
    def test_sorted_most_urgent_first(self) -> None:
        alerts = evaluate_alerts(_current(apparent=46, wind=75), _daily(uv=12), _air(310))
        ranks = [alert.severity.rank for alert in alerts]
        assert ranks == sorted(ranks, reverse=True)
        assert len(alerts) == 4

    def test_custom_thresholds(self) -> None:
        limits = AlertThresholds(heat_caution_c=30.0)
        assert evaluate_alerts(_current(apparent=31), _daily(), thresholds=limits)

    def test_threshold_model_is_frozen(self) -> None:
        limits = AlertThresholds()
        try:
            limits.heat_caution_c = 50.0  # type: ignore[misc]
        except Exception:
            return
        raise AssertionError("thresholds must be frozen")

    def test_disclaimer_ships_with_module(self) -> None:
        assert "هشدار رسمی" in ALERTS_DISCLAIMER_FA
