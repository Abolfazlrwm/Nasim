"""Tests for the Open-Meteo weather provider (recorded fixtures, no network)."""

from __future__ import annotations

from typing import Any

import httpx
import pytest

from nasim.cache import InMemoryCache
from nasim.errors import ProviderDataError, ProviderError
from nasim.weather.models import WeatherCondition, condition_from_wmo
from nasim.weather.open_meteo import OpenMeteoWeatherProvider


@pytest.fixture
def provider(client_factory: Any, forecast_fixture: dict[str, Any]) -> OpenMeteoWeatherProvider:
    client = client_factory([forecast_fixture])
    return OpenMeteoWeatherProvider(client)


class TestConditionMapping:
    @pytest.mark.parametrize(
        ("code", "expected"),
        [
            (0, WeatherCondition.CLEAR),
            (2, WeatherCondition.PARTLY_CLOUDY),
            (3, WeatherCondition.OVERCAST),
            (45, WeatherCondition.FOG),
            (63, WeatherCondition.RAIN),
            (75, WeatherCondition.SNOW),
            (95, WeatherCondition.THUNDERSTORM),
            (99, WeatherCondition.THUNDERSTORM_HAIL),
        ],
    )
    def test_known_codes(self, code: int, expected: WeatherCondition) -> None:
        assert condition_from_wmo(code) is expected

    def test_unknown_code_degrades(self) -> None:
        assert condition_from_wmo(9999) is WeatherCondition.UNKNOWN

    def test_labels_are_persian(self) -> None:
        assert WeatherCondition.CLEAR.label_fa == "صاف"
        assert WeatherCondition.RAIN.label_fa == "بارانی"
        assert WeatherCondition.THUNDERSTORM_HAIL.label_fa == "رعد و برق همراه با تگرگ"


class TestParseForecast:
    def test_current_fields(self, provider: OpenMeteoWeatherProvider) -> None:
        forecast = provider.get_forecast(35.6892, 51.389)
        current = forecast.current
        assert current.temperature_c == 8.4
        assert current.apparent_temperature_c == 5.9
        assert current.humidity_pct == 42
        assert current.wind_kmh == 14.2
        assert current.wind_direction_deg == 300
        assert current.cloud_cover_pct == 75
        assert current.precipitation_mm == 0.0
        assert current.weather_code == 3
        assert current.condition is WeatherCondition.OVERCAST
        assert current.is_day is False

    def test_daily_fields(self, provider: OpenMeteoWeatherProvider) -> None:
        forecast = provider.get_forecast(35.6892, 51.389)
        assert len(forecast.daily) == 3
        day2 = forecast.daily[1]
        assert day2.condition is WeatherCondition.RAIN
        assert day2.precipitation_probability_pct == 85
        assert day2.sunrise is not None and day2.sunset is not None
        assert day2.uv_index_max == pytest.approx(2.4)

    def test_metadata(self, provider: OpenMeteoWeatherProvider) -> None:
        forecast = provider.get_forecast(35.6892, 51.389)
        assert forecast.provider == "open-meteo"
        assert forecast.timezone == "Asia/Tehran"
        assert forecast.lat == pytest.approx(35.7)
        assert forecast.lon == pytest.approx(51.40001)


class TestProviderBehavior:
    def test_days_clamped_to_spec_range(
        self, client_factory: Any, forecast_fixture: dict[str, Any]
    ) -> None:
        # days=0 clamps to 1, days=100 clamps to 16 -> two distinct cache
        # keys, both served by the two queued responses (values must parse).
        provider = OpenMeteoWeatherProvider(client_factory([forecast_fixture, forecast_fixture]))
        assert provider.get_forecast(35.6892, 51.389, days=0) is not None
        assert provider.get_forecast(35.6892, 51.389, days=100) is not None

    def test_cache_hits_before_ttl(
        self, client_factory: Any, forecast_fixture: dict[str, Any]
    ) -> None:
        # A single queued response must serve both calls if caching works.
        client = client_factory([forecast_fixture])
        provider = OpenMeteoWeatherProvider(client)
        first = provider.get_forecast(35.6892, 51.389)
        second = provider.get_forecast(35.6892, 51.389)
        assert first is second

    def test_cache_key_separates_locations(self, forecast_fixture: dict[str, Any]) -> None:
        handler_calls: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            handler_calls.append(request)
            return httpx.Response(200, json=forecast_fixture)

        provider = OpenMeteoWeatherProvider(httpx.Client(transport=httpx.MockTransport(handler)))
        provider.get_forecast(35.6892, 51.389)
        provider.get_forecast(32.0, 52.0)  # different location -> second fetch
        assert len(handler_calls) == 2

    def test_error_payload_raises_friendly_error(self, client_factory: Any) -> None:
        client = client_factory([{"error": True, "reason": "Daily API request limit exceeded."}])
        provider = OpenMeteoWeatherProvider(client)
        with pytest.raises(ProviderDataError) as exc_info:
            provider.get_forecast(35.6892, 51.389)
        assert "سرویس" in exc_info.value.user_message_fa

    def test_malformed_payload_raises_data_error(self, client_factory: Any) -> None:
        client = client_factory([{"latitude": 35.7}])  # no current/daily blocks
        provider = OpenMeteoWeatherProvider(client)
        with pytest.raises(ProviderDataError):
            provider.get_forecast(35.6892, 51.389)

    def test_http_500_retries_then_succeeds(
        self, client_factory: Any, forecast_fixture: dict[str, Any], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        handler_calls: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            handler_calls.append(request)
            if len(handler_calls) == 1:
                return httpx.Response(503)
            return httpx.Response(200, json=forecast_fixture)

        provider = OpenMeteoWeatherProvider(httpx.Client(transport=httpx.MockTransport(handler)))
        monkeypatch.setattr("time.sleep", lambda _seconds: None)
        forecast = provider.get_forecast(35.6892, 51.389)
        assert forecast.current.temperature_c == 8.4
        assert len(handler_calls) == 2

    def test_http_404_raises_provider_error(self, client_factory: Any) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(404)

        provider = OpenMeteoWeatherProvider(httpx.Client(transport=httpx.MockTransport(handler)))
        with pytest.raises(ProviderError):
            provider.get_forecast(35.6892, 51.389)

    def test_custom_cache_shared_between_calls(
        self, client_factory: Any, forecast_fixture: dict[str, Any]
    ) -> None:
        cache = InMemoryCache()
        client = client_factory([forecast_fixture])
        provider = OpenMeteoWeatherProvider(client, cache=cache)
        provider.get_forecast(35.6892, 51.389)
        assert any(key.startswith("weather:open-meteo") for key in cache._entries)
