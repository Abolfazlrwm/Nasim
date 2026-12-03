"""Tests for AQI categories, models and the Open-Meteo air-quality provider."""

from __future__ import annotations

from typing import Any

import pytest

from nasim.aqi.categories import AQICategory, category_for_aqi
from nasim.aqi.models import AirQuality, Pollutant
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.errors import ProviderDataError, ProviderError


class TestCategories:
    @pytest.mark.parametrize(
        ("aqi", "expected"),
        [
            (0, AQICategory.GOOD),
            (50, AQICategory.GOOD),
            (51, AQICategory.MODERATE),
            (100, AQICategory.MODERATE),
            (101, AQICategory.USG),
            (150, AQICategory.USG),
            (151, AQICategory.UNHEALTHY),
            (200, AQICategory.UNHEALTHY),
            (201, AQICategory.VERY_UNHEALTHY),
            (300, AQICategory.VERY_UNHEALTHY),
            (301, AQICategory.HAZARDOUS),
            (500, AQICategory.HAZARDOUS),
        ],
    )
    def test_boundaries(self, aqi: int, expected: AQICategory) -> None:
        assert category_for_aqi(aqi) is expected

    def test_persian_labels(self) -> None:
        assert AQICategory.GOOD.label_fa == "خوب"
        assert AQICategory.USG.label_fa == "ناسالم برای گروه‌های حساس"
        assert AQICategory.HAZARDOUS.label_fa == "خطرناک"

    def test_epa_colors(self) -> None:
        assert AQICategory.GOOD.color_hex == "#00e400"
        assert AQICategory.HAZARDOUS.color_hex == "#7e0023"


class TestModels:
    def test_pollutant_labels_fa(self) -> None:
        assert Pollutant.PM2_5.label_fa == "ذرات معلق کمتر از ۲.۵ میکرون"

    def test_note_fa_always_labels_estimate(self) -> None:
        air = AirQuality(
            lat=35.7,
            lon=51.4,
            time="2026-12-03T17:30",
            aqi_us=154,
            category=AQICategory.UNHEALTHY,
            provider="open-meteo",
        )
        assert "مدل" in air.note_fa()


class TestOpenMeteoProvider:
    def test_parse_recorded_fixture(
        self, client_factory: Any, air_quality_fixture: dict[str, Any]
    ) -> None:
        provider = OpenMeteoAirQualityProvider(client_factory([air_quality_fixture]))
        air = provider.get_air_quality(35.6892, 51.389)
        assert air.aqi_us == 154
        assert air.category is AQICategory.UNHEALTHY
        assert air.dominant_pollutant is Pollutant.PM2_5  # highest sub-index (154)
        assert air.pollutants_ug_m3[Pollutant.PM10] == pytest.approx(59.8)
        assert air.pollutants_ug_m3[Pollutant.CO] == pytest.approx(5323.0)
        assert air.provider == "open-meteo"
        assert air.model_estimate is True
        assert air.time.year == 2026 and air.time.hour == 17

    def test_caching(self, client_factory: Any, air_quality_fixture: dict[str, Any]) -> None:
        # Only one queued response: a cache miss on the 2nd call would raise
        # inside the mock transport, so this doubles as a cache-hit test.
        provider = OpenMeteoAirQualityProvider(client_factory([air_quality_fixture]))
        first = provider.get_air_quality(35.6892, 51.389)
        second = provider.get_air_quality(35.6892, 51.389)
        assert first is second

    def test_missing_aqi_degrades_gracefully(self, client_factory: Any) -> None:
        payload = {"latitude": 35.7, "longitude": 51.4, "current": {"time": "2026-12-03T17:30"}}
        provider = OpenMeteoAirQualityProvider(client_factory([payload]))
        air = provider.get_air_quality(35.7, 51.4)
        assert air.aqi_us is None
        assert air.category is None
        assert air.dominant_pollutant is None
        assert air.pollutants_ug_m3 == {}

    def test_missing_subindices_keeps_aqi(self, client_factory: Any) -> None:
        payload = {
            "latitude": 35.7,
            "longitude": 51.4,
            "current": {"time": "2026-12-03T17:30", "us_aqi": 88},
        }
        provider = OpenMeteoAirQualityProvider(client_factory([payload]))
        air = provider.get_air_quality(35.7, 51.4)
        assert air.aqi_us == 88
        assert air.category is AQICategory.MODERATE
        assert air.dominant_pollutant is None

    def test_error_payload_raises(self, client_factory: Any) -> None:
        payload = {"error": True, "reason": "Minutely API request limit exceeded."}
        provider = OpenMeteoAirQualityProvider(client_factory([payload]))
        with pytest.raises(ProviderDataError):
            provider.get_air_quality(35.7, 51.4)

    def test_http_500_retries_then_raises(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import httpx

        monkeypatch.setattr("time.sleep", lambda _seconds: None)
        provider = OpenMeteoAirQualityProvider(
            httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(500)))
        )
        with pytest.raises(ProviderError):
            provider.get_air_quality(35.7, 51.4)
