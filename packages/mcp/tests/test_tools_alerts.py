"""Tests for the get_alerts MCP tool (offline, injected fakes)."""

from __future__ import annotations

import pytest
from fakes import FakeAirQualityProvider, FakeWeatherProvider
from nasim_mcp.tools.alerts import _get_alerts


def _providers(
    temperature: float = 12.0,
    wind: float = 8.0,
    code: int = 0,
    aqi: int = 42,
) -> tuple[FakeWeatherProvider, FakeAirQualityProvider]:
    return (
        FakeWeatherProvider(temperature=temperature, wind=wind, weather_code=code),
        FakeAirQualityProvider(aqi_us=aqi),
    )


class TestGetAlerts:
    def test_calm_city_has_no_alerts_and_disclaimer(self) -> None:
        weather, air = _providers()
        result = _get_alerts("تهران", providers=(weather, air))
        assert result["تعداد_هشدارها"] == 0
        assert result["هشدارها"] == []
        assert result["یادداشت_بدون_هشدار"] == "هم‌اکنون هشدار فعالی نداریم."
        assert "هشدار رسمی" in result["سلب_مسئولیت"]
        assert result["شهر"] == "تهران"

    def test_unhealthy_air_yields_warning_alert(self) -> None:
        weather, air = _providers(aqi=160)
        result = _get_alerts("اهواز", providers=(weather, air))
        assert result["تعداد_هشدارها"] == 1
        alert = result["هشدارها"][0]
        assert alert["کد"] == "air_quality"
        assert alert["شدت"] == "هشدار"
        assert "ناسالم برای همه‌ی افراد" in alert["عنوان"]

    def test_heat_and_wind_both_reported(self) -> None:
        weather, air = _providers(temperature=47.0, wind=80.0)
        result = _get_alerts("بندرعباس", providers=(weather, air))
        kinds = {alert["کد"] for alert in result["هشدارها"]}
        assert kinds == {"heat", "wind"}
        assert all(alert["شدت"] == "خطر" for alert in result["هشدارها"])

    def test_sensitive_group_gets_caution_at_usg(self) -> None:
        weather, air = _providers(aqi=110)
        result = _get_alerts("تهران", "elderly", providers=(weather, air))
        assert result["تعداد_هشدارها"] == 1
        assert result["هشدارها"][0]["شدت"] == "احتیاط"

    def test_invalid_group_is_persian_value_error(self) -> None:
        weather, air = _providers()
        with pytest.raises(ValueError, match="مقادیر مجاز"):
            _get_alerts("تهران", "astronaut", providers=(weather, air))

    def test_unknown_city_raises_city_not_found(self) -> None:
        weather, air = _providers()
        with pytest.raises(Exception, match="پیدا نشد"):
            _get_alerts("بی‌شهری", providers=(weather, air))
