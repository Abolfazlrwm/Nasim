"""Worker visibility on the operator dashboard (v1.7.0, ADR 0021).

The multiplication problem, made visible: with ``uvicorn --workers 4``
and in-process counters, nothing told the operator the «۱۰ پیام در روز»
promise had quietly become 40. Now every /internal/stats response says
which pid answered, how many workers are declared, how many are alive
in the shared file (when sharing is on) — and warns, in Persian, when
declared workers multiply in-process counters.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from nasim_api.config import Settings
from nasim_api.hardening import (
    SqliteSlidingWindowRateLimiter,
    build_limiter,
)
from pydantic import ValidationError


@pytest.fixture()
def client_factory(monkeypatch: pytest.MonkeyPatch):
    from nasim_api import deps

    def make(**env: str) -> TestClient:
        for key, value in (
            ("NASIM_ADMIN_TOKEN", "op-token"),
            ("NASIM_CHAT_PROVIDER", "echo"),
        ):
            monkeypatch.setenv(key, value)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        monkeypatch.setattr(deps, "_settings", None)
        monkeypatch.setattr(deps, "_chat_engine", None)
        monkeypatch.setattr(deps, "_city_repository", None)
        return TestClient(build_app_from_env())

    def build_app_from_env():
        from nasim_api.main import build_app

        return build_app()

    return make


H = {"X-Admin-Token": "op-token"}


class TestInProcessVisibility:
    def test_stats_says_which_process_answered(self, client_factory) -> None:
        client = client_factory(NASIM_WORKERS="1")
        data = client.get("/internal/stats", headers=H).json()
        assert isinstance(data["process"]["pid"], int)
        assert data["process"]["shared_state"] is False
        assert data["process"]["workers_declared"] == 1
        assert data["process"]["workers_live"] is None  # in-memory: unknown
        assert "advisory_fa" not in data  # one worker, nothing multiplied

    def test_declared_workers_trigger_honest_advisory(self, client_factory) -> None:
        client = client_factory(NASIM_WORKERS="4")
        data = client.get("/internal/stats", headers=H).json()
        assert data["process"]["workers_declared"] == 4
        advisory = data["advisory_fa"]
        assert "NASIM_SHARED_STATE_DB" in advisory
        assert "۴" in advisory  # Persian digits for the Persian dashboard
        assert "ضرب می‌شوند" in advisory

    def test_shared_state_silences_the_advisory(self, client_factory, tmp_path) -> None:
        client = client_factory(
            NASIM_WORKERS="4",
            NASIM_SHARED_STATE_DB=str(tmp_path / "shared.db"),
        )
        data = client.get("/internal/stats", headers=H).json()
        assert data["process"]["shared_state"] is True
        assert data["process"]["workers_live"] == 1  # the answering pid
        assert "advisory_fa" not in data  # sharing on ⇒ no multiplication

    def test_dashboard_renders_the_new_fields(self, client_factory) -> None:
        client = client_factory(NASIM_WORKERS="2")
        html = client.get("/internal/dashboard", headers=H).text
        assert "فرآیند و workerها" in html
        assert "advisory_fa" in html  # the warn banner wiring
        assert "workers_live" in html
        assert "نامشخص — درون‌فرآیندی" in html


class TestWorkersConfig:
    def test_invalid_values_fail_fast(self, monkeypatch: pytest.MonkeyPatch) -> None:
        with pytest.raises(ValidationError):
            Settings(workers=0)
        with pytest.raises(ValidationError):
            Settings(workers=257)
        monkeypatch.setenv("NASIM_WORKERS", "not-a-number")
        with pytest.raises(ValidationError):
            Settings()
        monkeypatch.delenv("NASIM_WORKERS")
        assert Settings(workers=8).workers == 8

    def test_env_maps_via_prefix(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("NASIM_WORKERS", "3")
        assert Settings().workers == 3


class TestHeartbeat:
    @pytest.fixture()
    def db_path(self, tmp_path):
        return str(tmp_path / "heartbeat.db")

    def test_piggyback_and_explicit_touch(self, db_path: str) -> None:
        worker_a = SqliteSlidingWindowRateLimiter(10, 60, path=db_path)
        worker_b = SqliteSlidingWindowRateLimiter(10, 60, path=db_path)
        worker_a.hit("ip", now=1000.0)  # heartbeat rides the same tx
        worker_b.touch_worker(now=1000.0)
        assert worker_a.live_workers(now=1000.0) == 2
        assert worker_b.live_workers(now=1000.0) == 2

    def test_stale_heartbeat_leaves_the_window(self, db_path: str) -> None:
        limiter = SqliteSlidingWindowRateLimiter(10, 60, path=db_path)
        limiter.touch_worker(now=1000.0)
        assert limiter.live_workers(now=1010.0) == 1
        assert limiter.live_workers(now=1061.0) == 0  # 60s window

    def test_in_memory_is_honestly_unknown(self) -> None:
        limiter = build_limiter(Settings(shared_state_db=None))
        assert limiter.touch_worker() is None
        assert limiter.live_workers() is None
