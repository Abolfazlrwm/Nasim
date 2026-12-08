"""The SQLite shared rate limiter (v1.6.0): one window, many workers.

``uvicorn --workers 4`` quietly turns a 120/min limit into 480/min —
these tests pin the shared-file behavior: two instances are one
counter, retry_after is honest, the dashboard reads the same window,
and the in-memory default stays the default.
"""

from __future__ import annotations

import asyncio
import time
from itertools import pairwise

import httpx
import pytest
from fastapi.testclient import TestClient
from nasim_api.config import Settings
from nasim_api.hardening import (
    SqliteSlidingWindowRateLimiter,
    build_limiter,
)
from nasim_api.main import build_app


@pytest.fixture()
def db_path(tmp_path):
    return str(tmp_path / "shared-hits.db")


class TestSharedWindow:
    def test_two_instances_are_one_counter(self, db_path: str) -> None:
        worker_a = SqliteSlidingWindowRateLimiter(3, 60, path=db_path)
        worker_b = SqliteSlidingWindowRateLimiter(3, 60, path=db_path)
        now = 1000.0

        assert worker_a.hit("ip", now=now)[0] is True
        assert worker_b.hit("ip", now=now)[0] is True
        assert worker_a.hit("ip", now=now)[0] is True

        # worker B refuses what A+B together spent — the promise holds
        allowed, retry_after = worker_b.hit("ip", now=now)
        assert allowed is False
        assert 0 < retry_after <= 60

        allowed, _ = worker_a.hit("other", now=now)
        assert allowed is True  # independent keys

    def test_window_slides(self, db_path: str) -> None:
        limiter = SqliteSlidingWindowRateLimiter(2, 60, path=db_path)
        assert limiter.hit("ip", now=100.0)[0] is True
        assert limiter.hit("ip", now=101.0)[0] is True
        allowed, retry_after = limiter.hit("ip", now=102.0)
        assert allowed is False
        assert retry_after == pytest.approx(58.0, abs=1.1)
        # after the window, room again
        assert limiter.hit("ip", now=170.0)[0] is True

    def test_snapshot_sees_combined_hits(self, db_path: str) -> None:
        worker_a = SqliteSlidingWindowRateLimiter(10, 60, path=db_path)
        worker_b = SqliteSlidingWindowRateLimiter(10, 60, path=db_path)
        worker_a.hit("1.2.3.4", now=100.0)
        worker_b.hit("1.2.3.4", now=101.0)
        worker_a.hit("5.6.7.8", now=101.0)
        assert worker_b.snapshot(now=102.0) == {"1.2.3.4": 2, "5.6.7.8": 1}
        assert worker_a.snapshot(now=102.0) == worker_b.snapshot(now=102.0)

    def test_wall_clock_default(self, db_path: str) -> None:
        # no `now` passed ⇒ wall time (shared clock across processes),
        # not per-process monotonic
        limiter = SqliteSlidingWindowRateLimiter(5, 60, path=db_path)
        allowed, _ = limiter.hit("ip")
        assert allowed is True


class TestFactoryWiring:
    def test_default_is_in_memory(self) -> None:
        settings = Settings(shared_state_db=None)
        assert type(build_limiter(settings)).__name__ == "SlidingWindowRateLimiter"

    def test_env_picks_sqlite(self) -> None:
        settings = Settings(shared_state_db="/tmp/nasim-shared.db")
        assert type(build_limiter(settings)).__name__ == "SqliteSlidingWindowRateLimiter"

    def test_disabled_limit_still_disabled(self, db_path: str) -> None:
        limiter = SqliteSlidingWindowRateLimiter(0, 60, path=db_path)
        for _ in range(50):
            assert limiter.hit("ip")[0] is True


class TestAppWiring:
    def test_app_uses_shared_store_and_dashboard_reads_it(
        self, tmp_path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from nasim_api import deps

        db = str(tmp_path / "app-state.db")
        monkeypatch.setenv("NASIM_SHARED_STATE_DB", db)
        monkeypatch.setenv("NASIM_ADMIN_TOKEN", "op-token")
        monkeypatch.setenv("NASIM_CHAT_PROVIDER", "echo")
        monkeypatch.setattr(deps, "_settings", None)
        monkeypatch.setattr(deps, "_chat_engine", None)
        monkeypatch.setattr(deps, "_city_repository", None)
        client = TestClient(build_app())

        from nasim_api.hardening import SqliteSlidingWindowRateLimiter as SqliteLimiter

        assert isinstance(client.app.state.limiter, SqliteLimiter)
        for _ in range(3):
            client.get("/v1/cities?q=تهران")
        data = client.get("/internal/stats", headers={"X-Admin-Token": "op-token"}).json()
        assert data["limiter"]["active_keys"] == 1
        assert data["limiter"]["total_hits_in_window"] == 3

    def test_two_app_instances_share_the_limit(
        self, tmp_path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from nasim_api import deps

        db = str(tmp_path / "two-apps.db")
        for env in ("NASIM_SHARED_STATE_DB",):
            monkeypatch.setenv(env, db)
        monkeypatch.delenv("NASIM_ADMIN_TOKEN", raising=False)
        monkeypatch.setattr(deps, "_settings", None)
        monkeypatch.setattr(deps, "_chat_engine", None)
        monkeypatch.setattr(deps, "_city_repository", None)

        first = TestClient(build_app())
        second = TestClient(build_app())
        # two "workers": 4 app requests total inside a 5-per-window limit
        from nasim_api.hardening import SqliteSlidingWindowRateLimiter as SqliteLimiter

        limiter = first.app.state.limiter
        assert isinstance(limiter, SqliteLimiter)
        limiter.max_requests = 5
        limiter2 = second.app.state.limiter
        limiter2.max_requests = 5

        # NOTE: /healthz is limiter-exempt — use a counted path
        statuses = [first.get("/v1/cities?q=تهران").status_code for _ in range(5)]
        assert all(code == 200 for code in statuses)
        # the 6th request from the OTHER app instance is refused:
        statuses = [second.get("/v1/cities?q=تهران").status_code for _ in range(2)]
        assert 429 in statuses


class TestEventLoop:
    @pytest.mark.anyio
    async def test_shared_store_io_never_blocks_the_event_loop(
        self, db_path: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # BEGIN IMMEDIATE waits up to busy_timeout (5 s) for other workers;
        # simulate a 1 s wait: inline it freezes the loop for >= 1 s, off the
        # loop the longest gap stays far below half of that, even under tracing.
        original_hit = SqliteSlidingWindowRateLimiter.hit

        def contended_hit(
            self: SqliteSlidingWindowRateLimiter, key: str, now: float | None = None
        ) -> tuple[bool, float]:
            time.sleep(1.0)
            return original_hit(self, key, now)

        monkeypatch.setattr(SqliteSlidingWindowRateLimiter, "hit", contended_hit)
        app = build_app(Settings(_env_file=None, rate_limit_max=5, shared_state_db=db_path))
        beats: list[float] = []

        async def heartbeat() -> None:
            while True:
                beats.append(time.perf_counter())
                await asyncio.sleep(0.01)

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            beat = asyncio.create_task(heartbeat())
            await asyncio.sleep(0)  # first beat before the request starts
            try:
                response = await client.get("/v1/cities?q=a")
            finally:
                beat.cancel()
        beats.append(time.perf_counter())
        assert response.status_code == 200
        longest_stall = max(later - earlier for earlier, later in pairwise(beats))
        assert longest_stall < 0.5, f"event loop stalled for {longest_stall:.2f} s"

    def test_in_memory_limiter_stays_on_the_loop(self) -> None:
        # No I/O, no thread hop: the default store answers inline.
        assert build_limiter(Settings(_env_file=None)).blocks_on_io is False
        assert SqliteSlidingWindowRateLimiter.blocks_on_io is True
