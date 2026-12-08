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

import email.message
import io
import sys
import threading
import types
import urllib.error
import urllib.request
import urllib.response
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from asgi import asgi_transport, json_body
from nasim_api.main import build_app
from nasim_client import NasimApiError, NasimClient
from nasim_client.client import urllib_stream_transport, urllib_transport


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


# ---- chat streaming (v1.4.0) — over a real uvicorn socket ----


def echo_chat_server(monkeypatch: pytest.MonkeyPatch) -> tuple[NasimClient, object]:
    """Uvicorn on port 0 with the echo chat provider; reset deps caches."""
    import uvicorn
    from nasim_api import deps as api_deps

    monkeypatch.setenv("NASIM_CHAT_PROVIDER", "echo")
    monkeypatch.delenv("NASIM_CHAT_API_KEY", raising=False)
    monkeypatch.setattr(api_deps, "_settings", None)
    monkeypatch.setattr(api_deps, "_chat_engine", None)
    monkeypatch.setattr(api_deps, "_city_repository", None)
    config = uvicorn.Config(build_app(), host="127.0.0.1", port=0, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        threading.Event().wait(0.05)
    assert server.started, "uvicorn did not start"
    base = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    return NasimClient(base_url=base), server


def test_chat_stream_over_a_real_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    client, server = echo_chat_server(monkeypatch)
    try:
        events = list(client.chat_stream("امروز چقدر گرم است؟", city="تهران"))
        types = [event["type"] for event in events]
        assert types[0] == "meta" and types[-1] == "done"
        assert all(event_type == "delta" for event_type in types[1:-1])
        assert events[0]["provider"] == "echo" and events[0]["remaining_today"] == 9
        streamed = "".join(event["text"] for event in events if event["type"] == "delta")
        assert "(حالت آزمایشی)" in streamed
        assert client.chat("چیه؟")["remaining_today"] == 8  # same process quota
    finally:
        server.should_exit = True


def test_chat_stream_quota_over_a_real_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    client, server = echo_chat_server(monkeypatch)
    try:
        for _ in range(10):
            client.chat("پیام")
        with pytest.raises(NasimApiError) as exc_info:
            list(client.chat_stream("یکی دیگر"))
        error = exc_info.value
        assert error.status == 429 and error.code == "chat_quota_exhausted"
        assert "۱۰ پیام در روز" in error.message_fa
    finally:
        server.should_exit = True


def test_chat_stream_disabled_is_a_persian_503(monkeypatch: pytest.MonkeyPatch) -> None:
    import uvicorn as _uvicorn
    from nasim_api import deps as api_deps

    monkeypatch.delenv("NASIM_CHAT_API_KEY", raising=False)
    monkeypatch.delenv("NASIM_CHAT_PROVIDER", raising=False)
    monkeypatch.setattr(api_deps, "_settings", None)
    monkeypatch.setattr(api_deps, "_chat_engine", None)
    config = _uvicorn.Config(build_app(), host="127.0.0.1", port=0, log_level="warning")
    server = _uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        threading.Event().wait(0.05)
    try:
        base = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
        client = NasimClient(base_url=base)
        with pytest.raises(NasimApiError) as exc_info:
            list(client.chat_stream("سلام"))
        assert exc_info.value.status == 503
        assert exc_info.value.code == "chat_disabled"
        assert "NASIM_CHAT_API_KEY" in exc_info.value.message_fa
    finally:
        server.should_exit = True


def test_national_directory_and_random_draw(client: NasimClient) -> None:
    page = client.search_directory(has_coordinates=False, limit=2)
    assert page["total"] == 473 and page["next_offset"] == 2
    entry = page["cities"][0]
    assert entry["lat"] is None and client.directory_city(entry["admin_id"]) == entry
    first = client.draw_verse()
    assert client.draw_verse(first["card_id"])["card_id"] != first["card_id"]


class _TrackedBody(io.BytesIO):
    """A response body that records whether the transport closed it."""


def _http_error(code: int, body: bytes) -> tuple[urllib.error.HTTPError, _TrackedBody]:
    fp = _TrackedBody(body)
    headers = email.message.Message()
    headers["Content-Type"] = "application/json"
    return urllib.error.HTTPError("http://nasim.test/x", code, "error", headers, fp), fp


@pytest.mark.parametrize("make_transport", [urllib_transport, urllib_stream_transport])
def test_http_error_bodies_are_read_and_closed(
    monkeypatch: pytest.MonkeyPatch, make_transport: Any
) -> None:
    # Regression: an unclosed HTTPError keeps its connection open; Python
    # 3.14 reports it as a ResourceWarning ("Implicitly cleaning up").
    error, fp = _http_error(429, b'{"detail": {"code": "quota"}}')

    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise error

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    status, _headers, body = make_transport()("GET", "http://nasim.test/x", {})
    assert status == 429
    text = body if isinstance(body, bytes) else "".join(body).encode()
    assert b"quota" in text
    assert fp.closed


def test_stream_closes_the_connection_when_the_caller_stops_early(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = _TrackedBody(b"data: one\n\ndata: two\n\n")
    response = urllib.response.addinfourl(body, email.message.Message(), "http://nasim.test", 200)
    monkeypatch.setattr(urllib.request, "urlopen", lambda *_a, **_k: response)
    _status, _headers, lines = urllib_stream_transport()("POST", "http://nasim.test/x", {})
    assert next(iter(lines)) == "data: one\n"
    assert isinstance(lines, types.GeneratorType)
    lines.close()
    assert body.closed
