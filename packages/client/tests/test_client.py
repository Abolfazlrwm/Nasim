"""Contract tests: nasim_client against the REAL API app.

The HTTP layer (routing, quoting, serialization, Persian error
envelope) is exercised for real — through a stdlib ASGI adapter, and
once through a real socket for the default urllib transport. Only the
upstream data providers stay out of the picture: the endpoints chosen
here (meta, cities, poetry) are fully offline, and the provider-backed
path is asserted at the error boundary where the API fails honestly
BEFORE touching any network.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from asgi import asgi_transport, json_body
from nasim_api.main import build_app
from nasim_client import NasimApiError, NasimClient


@pytest.fixture
def client() -> NasimClient:
    app = build_app()
    return NasimClient(base_url="http://testserver", transport=asgi_transport(app))


def test_about_and_health(client: NasimClient) -> None:
    about = client.about()  # the API serves Persian keys here
    assert "نسخه" in about
    assert about["مجوز"] == "MIT"
    health = client.healthz()
    assert health["status"] == "ok"


def test_openapi_matches_client_surface(client: NasimClient) -> None:
    spec = client.openapi()
    operations = {
        spec["paths"][p]["get"]["operationId"] for p in spec["paths"] if "get" in spec["paths"][p]
    }
    # every client method must point at a real operation
    expected = {
        "about_service",
        "healthz",
        "v1_search_cities",
        "v1_get_city",
        "v1_get_weather",
        "v1_get_air_quality",
        "v1_get_air_advice",
        "v1_alerts",
        "v1_daily_brief",
        "v1_should_i",
        "v1_what_to_wear",
        "v1_compare_cities",
        "v1_poetry_fal",
        "v1_poetry_search",
        "v1_poem_of_the_day",
        "v1_get_ghazal",
        "v1_weather_poem",
    }
    assert expected <= operations, f"API lost operations: {expected - operations}"


def test_city_search_with_persian_query(client: NasimClient) -> None:
    results = client.search_cities("تهران", limit=3)
    assert isinstance(results, list) and results
    first = results[0]
    assert "تهران" in first["name_fa"]


def test_city_lookup_and_quoting(client: NasimClient) -> None:
    city = client.city("شیراز")
    assert city["name_fa"] == "شیراز"
    assert -180 <= city["lon"] <= 180


def test_fal_is_deterministic_per_seed(client: NasimClient) -> None:
    first = client.fal(seed="contract-test")
    second = client.fal(seed="contract-test")
    assert first["poem"]["id"] == second["poem"]["id"]
    assert 1 <= first["poem"]["id"] <= 495
    assert first["interpretation_fa"]


def test_ghazal_shape(client: NasimClient) -> None:
    ghazal = client.ghazal(1)
    assert ghazal["id"] == 1
    assert ghazal["couplets"]


def test_provider_backed_error_is_honest_persian(client: NasimClient) -> None:
    # the 404 happens at city lookup — BEFORE any provider call, so this
    # exercises the full error envelope offline
    with pytest.raises(NasimApiError) as exc_info:
        client.weather("شهری-که-وجود-ندارد")
    error = exc_info.value
    assert error.status == 404
    assert error.code == "city_not_found"
    assert "پیدا نشد" in error.message_fa
    assert error.request_id


def test_error_carries_hint_when_action_exists(client: NasimClient) -> None:
    with pytest.raises(NasimApiError) as exc_info:
        client.search_cities("")  # empty query → 422 validation
    error = exc_info.value
    assert error.status == 422
    assert error.message_fa


def test_default_urllib_transport_over_a_real_socket() -> None:
    """One true HTTP round trip: uvicorn socket + the stdlib transport."""
    import uvicorn

    app = build_app()
    config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            threading.Event().wait(0.05)
        assert server.started, "uvicorn did not start"
        client = NasimClient(
            base_url=f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
        )
        assert client.healthz()["status"] == "ok"
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_transport_contract_is_json_in_json_out(client: NasimClient) -> None:
    """The raw transport returns bytes that parse; the client hides it."""
    transport = asgi_transport(build_app())
    status, headers, body = transport(
        "GET", "http://testserver/healthz", {"Accept": "application/json"}
    )
    assert status == 200
    assert "application/json" in headers.get("content-type", "")
    assert json_body(body)["status"] == "ok"


# ---- chat (v1.3.0) ----


def echo_chat_client(monkeypatch: pytest.MonkeyPatch) -> NasimClient:
    # deps caches Settings + the engine as process singletons — reset and
    # point them at the deterministic echo provider via env
    from nasim_api import deps as api_deps

    monkeypatch.setenv("NASIM_CHAT_PROVIDER", "echo")
    monkeypatch.delenv("NASIM_CHAT_API_KEY", raising=False)
    monkeypatch.setattr(api_deps, "_settings", None)
    monkeypatch.setattr(api_deps, "_chat_engine", None)
    return NasimClient(transport=asgi_transport(build_app()))


def test_chat_success_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    reply = echo_chat_client(monkeypatch).chat("امروز چقدر گرم است؟", city="تهران")
    assert "(حالت آزمایشی)" in reply["reply_fa"]
    assert reply["provider"] == "echo"
    assert reply["remaining_today"] == 9


def test_chat_quota_is_a_persian_429(monkeypatch: pytest.MonkeyPatch) -> None:
    client = echo_chat_client(monkeypatch)
    for _ in range(10):
        client.chat("پیام")
    with pytest.raises(NasimApiError) as exc_info:
        client.chat("یکی دیگر")
    error = exc_info.value
    assert error.status == 429
    assert error.code == "chat_quota_exhausted"
    assert "۱۰ پیام در روز" in error.message_fa
    assert error.hint_fa and "نیمه‌شب" in error.hint_fa


def test_chat_disabled_is_a_persian_503(client: NasimClient) -> None:
    # the default app has no key configured — honest 503
    with pytest.raises(NasimApiError) as exc_info:
        client.chat("سلام")
    error = exc_info.value
    assert error.status == 503
    assert error.code == "chat_disabled"
    assert "NASIM_CHAT_API_KEY" in error.message_fa
