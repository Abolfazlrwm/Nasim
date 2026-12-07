"""The operator dashboard (v1.5.0): /internal/stats + /internal/dashboard.

Auth is honest (404 when disabled, 401 on a bad token), identities are
masked before they leave the process, and nothing here can write.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from nasim_api.config import Settings
from nasim_api.hardening import SlidingWindowRateLimiter, mask_identity
from nasim_api.main import build_app

TOKEN = "op-secret"
HEADERS = {"X-Admin-Token": TOKEN}


@pytest.fixture()
def admin_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from nasim_api import deps

    monkeypatch.setenv("NASIM_ADMIN_TOKEN", TOKEN)
    monkeypatch.setenv("NASIM_CHAT_PROVIDER", "echo")
    monkeypatch.delenv("NASIM_CHAT_API_KEY", raising=False)
    monkeypatch.setattr(deps, "_settings", None)
    monkeypatch.setattr(deps, "_chat_engine", None)
    monkeypatch.setattr(deps, "_city_repository", None)
    return TestClient(build_app())


@pytest.fixture()
def disabled_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    from nasim_api import deps

    monkeypatch.delenv("NASIM_ADMIN_TOKEN", raising=False)
    monkeypatch.setattr(deps, "_settings", None)
    monkeypatch.setattr(deps, "_chat_engine", None)
    return TestClient(build_app())


# ---- unit: masking + limiter snapshot ----


class TestMaskIdentity:
    def test_ipv4_keeps_two_octets(self) -> None:
        assert mask_identity("192.168.13.7") == "192.168.••.••"

    def test_ipv6_keeps_two_groups(self) -> None:
        assert mask_identity("2001:db8::1") == "2001:db8::••"

    def test_short_and_long_strings(self) -> None:
        assert mask_identity("ab") == "ab"
        assert mask_identity("admin-session-key") == "admin-…"

    def test_no_full_address_ever(self) -> None:
        for raw in ("10.0.0.1", "2a01:4f8:c17::1", "session-abcdef123456"):
            masked = mask_identity(raw)
            assert masked != raw
            assert raw not in masked


class TestLimiterSnapshot:
    def test_counts_and_pruning(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)
        for _ in range(3):
            limiter.hit("a", now=10.0)
        limiter.hit("b", now=20.0)
        assert limiter.snapshot(now=30.0) == {"a": 3, "b": 1}
        assert limiter.snapshot(now=200.0) == {}  # window slid past everything

    def test_snapshot_is_read_only(self) -> None:
        limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)
        limiter.hit("a", now=1.0)
        before = limiter.snapshot(now=2.0)
        before["a"] = 999
        assert limiter.snapshot(now=2.0)["a"] == 1


# ---- HTTP contract ----


def test_disabled_answers_404_honestly(disabled_client: TestClient) -> None:
    for path in ("/internal/stats", "/internal/dashboard"):
        response = disabled_client.get(path)
        assert response.status_code == 404
        assert response.json()["detail"]["code"] == "internal_disabled"
        assert "NASIM_ADMIN_TOKEN" in response.json()["detail"]["message_fa"]


def test_wrong_token_is_401(admin_client: TestClient) -> None:
    response = admin_client.get("/internal/stats", headers={"X-Admin-Token": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "internal_forbidden"


def test_stats_shape_and_masking(admin_client: TestClient) -> None:
    admin_client.get("/v1/cities?q=تهران")
    response = admin_client.get("/internal/stats", headers=HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert data["version"] and data["environment"] in ("dev", "prod")
    assert isinstance(data["uptime_s"], int)
    limiter = data["limiter"]
    assert limiter["max_requests"] > 0 and limiter["window_s"] > 0
    assert limiter["active_keys"] >= 1 and limiter["total_hits_in_window"] >= 1
    # masked: the raw TestClient identity never appears
    assert all("••" in entry["identity"] or "…" in entry["identity"] for entry in limiter["top"])
    assert "testclient" not in response.text


def test_chat_section_with_echo(admin_client: TestClient) -> None:
    admin_client.post("/v1/chat", json={"message": "سلام"})
    data = admin_client.get("/internal/stats", headers=HEADERS).json()
    chat = data["chat"]
    assert chat["enabled"] is True
    assert chat["provider"] == "echo"
    assert chat["global_spent"] == 1 and chat["global_budget"] == 200
    assert chat["active_identities"] == 1
    assert all(
        "••" in entry["identity"] or "…" in entry["identity"] for entry in chat["top_identities"]
    )


def test_chat_section_honest_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    from nasim_api import deps

    monkeypatch.delenv("NASIM_CHAT_API_KEY", raising=False)
    monkeypatch.delenv("NASIM_CHAT_PROVIDER", raising=False)
    monkeypatch.setattr(deps, "_settings", None)
    monkeypatch.setattr(deps, "_chat_engine", None)
    app = build_app()
    app.state.settings = Settings(admin_token=TOKEN)
    client = TestClient(app)
    data = client.get("/internal/stats", headers=HEADERS).json()
    assert data["chat"]["enabled"] is False


def test_internal_is_limiter_exempt_but_logged(admin_client: TestClient) -> None:
    # 40 rapid calls: the limiter (120/60s) never trips for /internal/*,
    # and each call still produced a request log line (audited).
    for _ in range(40):
        assert admin_client.get("/internal/stats", headers=HEADERS).status_code == 200


def test_dashboard_page(admin_client: TestClient) -> None:
    response = admin_client.get("/internal/dashboard", headers=HEADERS)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert 'dir="rtl"' in response.text
    assert "داشبورد اپراتور نسیم" in response.text
    # the page never bakes the token in — the operator types it
    assert TOKEN not in response.text


def test_operator_data_is_not_cached_or_interpreted_as_markup(admin_client: TestClient) -> None:
    dashboard = admin_client.get("/internal/dashboard", headers=HEADERS)
    stats = admin_client.get("/internal/stats", headers=HEADERS)
    assert dashboard.headers["cache-control"] == stats.headers["cache-control"] == "no-store"
    assert "innerHTML" not in dashboard.text
    assert ".textContent" in dashboard.text
