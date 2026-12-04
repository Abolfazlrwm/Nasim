"""Tests for GET /v1/alerts/{name} — offline, via provider fakes."""

from __future__ import annotations

from api_fakes import MappingAirQualityProvider, MappingWeatherProvider
from fastapi.testclient import TestClient
from nasim_api.deps import air_quality_provider, city_repository, weather_provider


def _client(weather: MappingWeatherProvider, air: MappingAirQualityProvider) -> TestClient:
    app = build_app_for_alerts(weather, air)
    return TestClient(app)


def build_app_for_alerts(weather: MappingWeatherProvider, air: MappingAirQualityProvider):
    from nasim_api import build_app

    app = build_app()
    app.dependency_overrides[weather_provider] = lambda: weather
    app.dependency_overrides[air_quality_provider] = lambda: air
    return app


def _standard_providers() -> tuple[MappingWeatherProvider, MappingAirQualityProvider]:
    """Tehran mild/clean air, Shiraz rainy with unhealthy air."""
    repo = city_repository()
    tehran = repo.get_by_name("تهران")
    shiraz = repo.get_by_name("شیراز")
    weather = MappingWeatherProvider(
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
    air = MappingAirQualityProvider({(tehran.lat, tehran.lon): 42, (shiraz.lat, shiraz.lon): 160})
    return weather, air


def _repo():
    return city_repository()


class TestAlertsRoute:
    def test_calm_city_has_zero_alerts_with_note_and_disclaimer(self, client: TestClient) -> None:
        resp = client.get("/v1/alerts/تهران")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] == 0
        assert body["alerts"] == []
        assert "هشدار فعالی" in body["note_fa"]
        assert "هشدار رسمی سازمان هواشناسی" in body["disclaimer_fa"]
        assert body["city"]["name_fa"] == "تهران"

    def test_unhealthy_air_yields_warning(self) -> None:
        weather, air = _standard_providers()
        client = _client(weather, air)
        resp = client.get("/v1/alerts/شیراز")
        body = resp.json()
        assert body["count"] == 1
        alert = body["alerts"][0]
        assert alert["kind"]["value"] == "air_quality"
        assert alert["severity"]["value"] == "warning"
        assert "ناسالم برای همه‌ی افراد" in alert["title_fa"]
        assert alert["severity"]["color_hex"]

    def test_heat_danger_with_persian_digits(self) -> None:
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {(tehran.lat, tehran.lon): {"temperature": 47.0, "weather_code": 0, "wind": 8.0}}
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 42}),
        )
        resp = TestClient(app).get("/v1/alerts/تهران")
        alert = resp.json()["alerts"][0]
        assert alert["kind"]["value"] == "heat"
        assert alert["severity"]["value"] == "danger"
        assert "۴۵" in alert["message_fa"]

    def test_wind_danger(self) -> None:
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {(tehran.lat, tehran.lon): {"temperature": 12.0, "weather_code": 0, "wind": 80.0}}
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 42}),
        )
        resp = TestClient(app).get("/v1/alerts/تهران")
        alert = resp.json()["alerts"][0]
        assert alert["kind"]["value"] == "wind"
        assert alert["severity"]["value"] == "danger"

    def test_sensitive_group_lower_air_threshold(self) -> None:
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {(tehran.lat, tehran.lon): {"temperature": 12.0, "weather_code": 0, "wind": 8.0}}
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 110}),
        )
        resp = TestClient(app).get("/v1/alerts/تهران", params={"group": "respiratory"})
        alert = resp.json()["alerts"][0]
        assert alert["severity"]["value"] == "caution"

    def test_group_without_effect_for_general_public(self) -> None:
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {(tehran.lat, tehran.lon): {"temperature": 12.0, "weather_code": 0, "wind": 8.0}}
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 110}),
        )
        resp = TestClient(app).get("/v1/alerts/تهران")
        assert resp.json()["count"] == 0

    def test_alerts_sorted_most_urgent_first(self) -> None:
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {
                    (tehran.lat, tehran.lon): {
                        "temperature": 47.0,
                        "weather_code": 0,
                        "wind": 80.0,
                    }
                }
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 42}),
        )
        body = TestClient(app).get("/v1/alerts/تهران").json()
        severities = [alert["severity"]["value"] for alert in body["alerts"]]
        assert severities == ["danger", "danger"]

    def test_unknown_city_is_persian_404(self) -> None:
        weather, air = _standard_providers()
        client = _client(weather, air)
        resp = client.get("/v1/alerts/بی‌شهری")
        assert resp.status_code == 404
        assert "پیدا نشد" in resp.json()["detail"]["message_fa"]

    def test_openapi_includes_alerts(self, client: TestClient) -> None:
        spec = client.get("/openapi.json").json()
        assert "/v1/alerts/{name}" in spec["paths"]


class TestGroupValidation:
    def test_invalid_group_is_persian_422(self, client: TestClient) -> None:
        resp = client.get("/v1/alerts/تهران", params={"group": "cardiac_قلبی"})
        assert resp.status_code == 422
        error = resp.json()["detail"]["errors"][0]
        assert error["field"] == "group"
        assert "گزینه‌های مجاز" in error["message_fa"]


def _warm_tehran_app(*, wind: float = 8.0, aqi: int = 55) -> TestClient:
    """Tehran at apparent 32 °C, calm by default, clean-ish air.

    Calm under default thresholds (40 °C / 50 km/h / AQI 151) — so any
    alert in the custom-threshold tests is caused by the override alone.
    """
    repo = _repo()
    tehran = repo.get_by_name("تهران")
    app = build_app_for_alerts(
        MappingWeatherProvider(
            {(tehran.lat, tehran.lon): {"temperature": 34.0, "weather_code": 0, "wind": wind}}
        ),
        MappingAirQualityProvider({(tehran.lat, tehran.lon): aqi}),
    )
    return TestClient(app)


class TestCustomThresholds:
    def test_defaults_report_not_custom(self) -> None:
        resp = _warm_tehran_app().get("/v1/alerts/تهران")
        body = resp.json()
        assert body["thresholds_custom"] is False
        assert body["count"] == 0

    def test_lower_heat_threshold_fires_warning(self) -> None:
        resp = _warm_tehran_app().get("/v1/alerts/تهران", params={"heat_c": 30})
        body = resp.json()
        assert body["thresholds_custom"] is True
        assert body["count"] == 1
        assert body["alerts"][0]["kind"]["value"] == "heat"

    def test_lower_wind_threshold_fires_warning(self) -> None:
        resp = _warm_tehran_app(wind=30.0).get("/v1/alerts/تهران", params={"wind_kmh": 25})
        body = resp.json()
        assert body["thresholds_custom"] is True
        assert body["alerts"][0]["kind"]["value"] == "wind"

    def test_lower_aqi_threshold_fires_air_alert(self) -> None:
        resp = _warm_tehran_app(aqi=55).get("/v1/alerts/تهران", params={"aqi_min": 50})
        assert resp.json()["alerts"][0]["kind"]["value"] == "air_quality"

    def test_danger_tiers_not_dilutable(self) -> None:
        """Custom heat=55 keeps the danger tier at 45 °C: 47 °C still danger."""
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {(tehran.lat, tehran.lon): {"temperature": 49.0, "weather_code": 0, "wind": 8.0}}
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 42}),
        )
        resp = TestClient(app).get("/v1/alerts/تهران", params={"heat_c": 55})
        assert resp.json()["alerts"][0]["severity"]["value"] == "danger"

    def test_out_of_range_is_persian_422(self) -> None:
        resp = _warm_tehran_app().get("/v1/alerts/تهران", params={"heat_c": 90})
        assert resp.status_code == 422
        error = resp.json()["detail"]["errors"][0]
        assert error["field"] == "heat_c"
        assert "message_fa" in error

    def test_uv_and_rain_thresholds(self) -> None:
        repo = _repo()
        tehran = repo.get_by_name("تهران")
        app = build_app_for_alerts(
            MappingWeatherProvider(
                {
                    (tehran.lat, tehran.lon): {
                        "temperature": 24.0,
                        "weather_code": 0,
                        "wind": 8.0,
                        "precipitation": 30.0,
                    }
                }
            ),
            MappingAirQualityProvider({(tehran.lat, tehran.lon): 42}),
        )
        resp = TestClient(app).get("/v1/alerts/تهران", params={"rain_mm": 25, "uv_min": 5})
        kinds = {alert["kind"]["value"] for alert in resp.json()["alerts"]}
        assert kinds == {"heavy_rain"}
