"""POST /v1/chat contract tests — echo provider, no network, no key."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from api_fakes import MappingAirQualityProvider, MappingWeatherProvider
from nasim_api import build_app
from nasim_api import deps as api_deps
from nasim_api.deps import air_quality_provider, chat_engine, city_repository, weather_provider

TEHRAN = ZoneInfo("Asia/Tehran")


@pytest.fixture
def chat_client(monkeypatch):
    """The real app: chat engine = echo provider, quota clock pinned."""
    monkeypatch.setattr(api_deps, "_settings", None)
    monkeypatch.setattr(api_deps, "_chat_engine", None)
    monkeypatch.setattr(api_deps, "_city_repository", None)

    def build():
        app = build_app()
        repo = city_repository()
        tehran = repo.get_by_name("تهران")
        shiraz = repo.get_by_name("شیراز")
        app.dependency_overrides[weather_provider] = lambda: MappingWeatherProvider(
            {
                (tehran.lat, tehran.lon): {"temperature": 12.0, "weather_code": 0, "wind": 8.0},
                (shiraz.lat, shiraz.lon): {"temperature": 20.0, "weather_code": 65, "wind": 45.0},
            }
        )
        app.dependency_overrides[air_quality_provider] = lambda: MappingAirQualityProvider(
            {(tehran.lat, tehran.lon): 42, (shiraz.lat, shiraz.lon): 150}
        )
        return app

    return build


def _with_echo(app):
    from nasim.chat import ChatEngine, DailyQuota, EchoChatProvider

    fixed = datetime(2026, 12, 4, 12, 0, tzinfo=TEHRAN)
    engine = ChatEngine(
        EchoChatProvider(),
        DailyQuota(per_identity=10, global_budget=500, clock=lambda: fixed),
    )
    app.dependency_overrides[chat_engine] = lambda: engine
    return app


def test_success_with_provenance_and_header(chat_client) -> None:
    from fastapi.testclient import TestClient

    client = TestClient(_with_echo(chat_client()))
    response = client.post("/v1/chat", json={"message": "امروز هوا چطوره؟"})
    assert response.status_code == 200
    body = response.json()
    assert "(حالت آزمایشی)" in body["reply_fa"]
    assert body["provider"] == "echo"
    assert body["remaining_today"] == 9
    assert response.headers["X-Chat-Remaining"] == "9"


def test_city_context_rides_into_the_prompt(chat_client) -> None:
    # the echo provider echoes the LAST turn — which is the context block
    # plus the message — so the Persian context is visible in the reply
    from fastapi.testclient import TestClient

    app = chat_client()
    repo = city_repository()
    ahvaz = repo.get_by_name("اهواز")
    app.dependency_overrides[weather_provider] = lambda: MappingWeatherProvider(
        {(ahvaz.lat, ahvaz.lon): {"temperature": 20.0, "weather_code": 65, "wind": 45.0}}
    )
    app.dependency_overrides[air_quality_provider] = lambda: MappingAirQualityProvider(
        {(ahvaz.lat, ahvaz.lon): 150}
    )
    client = TestClient(_with_echo(app))
    response = client.post("/v1/chat", json={"message": "چیکار کنم؟", "city": "اهواز"})
    assert response.status_code == 200
    reply = response.json()["reply_fa"]
    assert "شهر: اهواز" in reply
    assert "دما: 20 درجه" in reply
    assert "شاخص کیفیت هوا: 150" in reply


def test_quota_exhaustion_is_persian_429_with_retry_after(chat_client) -> None:
    from fastapi.testclient import TestClient

    client = TestClient(_with_echo(chat_client()))
    for i in range(10):
        response = client.post("/v1/chat", json={"message": f"پیام {i}"})
        assert response.status_code == 200
    response = client.post("/v1/chat", json={"message": "یکی دیگر"})
    assert response.status_code == 429
    body = response.json()["detail"]
    assert body["code"] == "chat_quota_exhausted"
    assert "۱۰ پیام در روز" in body["message_fa"]
    assert "نیمه‌شب" in body["hint_fa"]
    assert int(response.headers["Retry-After"]) > 0


def test_too_long_message_is_persian_422(chat_client) -> None:
    from fastapi.testclient import TestClient

    client = TestClient(_with_echo(chat_client()))
    response = client.post("/v1/chat", json={"message": "ح" * 600})
    assert response.status_code == 422
    body = response.json()["detail"]
    assert body["code"] == "chat_invalid_message"
    assert "400" in body["message_fa"]
    # beyond the wire cap (800) pydantic's validation_error answers first
    response = client.post("/v1/chat", json={"message": "ح" * 900})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "validation_error"


def test_empty_message_is_validation_error(chat_client) -> None:
    from fastapi.testclient import TestClient

    client = TestClient(_with_echo(chat_client()))
    response = client.post("/v1/chat", json={"message": ""})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "validation_error"


def test_get_is_persian_405(chat_client) -> None:
    from fastapi.testclient import TestClient

    client = TestClient(_with_echo(chat_client()))
    response = client.get("/v1/chat")
    assert response.status_code == 405
    assert response.json()["detail"]["code"] == "method_not_allowed"


def test_unknown_city_is_404(chat_client) -> None:
    from fastapi.testclient import TestClient

    client = TestClient(_with_echo(chat_client()))
    response = client.post("/v1/chat", json={"message": "سلام", "city": "شهری-که-نیست"})
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "city_not_found"


def test_weather_failure_degrades_to_a_general_answer(chat_client) -> None:
    from fastapi.testclient import TestClient

    app = chat_client()

    def broken_weather():
        from nasim.errors import ProviderError

        class Broken:
            name = "broken"

            def get_forecast(self, lat, lon, days=1):
                raise ProviderError("upstream down")

        return Broken()

    app.dependency_overrides[weather_provider] = broken_weather
    client = TestClient(_with_echo(app))
    response = client.post("/v1/chat", json={"message": "سلام", "city": "تهران"})
    assert response.status_code == 200  # honest degradation, no fake numbers


def test_no_key_answers_honest_503(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    monkeypatch.setattr(api_deps, "_settings", None)
    monkeypatch.setattr(api_deps, "_chat_engine", None)
    monkeypatch.setattr(api_deps, "_city_repository", None)
    client = TestClient(build_app())
    response = client.post("/v1/chat", json={"message": "سلام"})
    assert response.status_code == 503
    body = response.json()["detail"]
    assert body["code"] == "chat_disabled"
    assert "NASIM_CHAT_API_KEY" in body["message_fa"]
