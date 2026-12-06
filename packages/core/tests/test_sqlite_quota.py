"""The SQLite shared quota (v1.6.0): one file, many workers, no overspend.

The in-process quota quietly multiplies under ``uvicorn --workers N`` —
each worker would get its own «۱۰ پیام در روز». These tests pin the
shared-file behavior: two instances are one counter, the budget can
never be overspent even under a thread race, and the Tehran day roll
clears the file.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from nasim.chat import SqliteDailyQuota

TEHRAN = ZoneInfo("Asia/Tehran")


def clock_at(year: int, month: int, day: int):
    moment = {"now": datetime(year, month, day, 12, tzinfo=TEHRAN)}
    return lambda: moment["now"], moment


@pytest.fixture()
def db_path(tmp_path):
    return str(tmp_path / "shared-quota.db")


class TestSharedAcrossInstances:
    def test_two_instances_are_one_counter(self, db_path: str) -> None:
        clock, _ = clock_at(2026, 12, 6)
        worker_a = SqliteDailyQuota(clock=clock, path=db_path)
        worker_b = SqliteDailyQuota(clock=clock, path=db_path)

        for _ in range(10):
            decision = worker_a.try_spend("ip-a")
            assert decision.allowed

        # the «۱۰ پیام در روز» promise survives worker boundaries:
        # worker B refuses the same identity A exhausted
        refused = worker_b.try_spend("ip-a")
        assert refused.allowed is False and refused.reason == "identity"
        assert worker_b.budget_left() == 190

        other = worker_b.try_spend("ip-b")
        assert other.allowed and other.remaining == 9
        assert worker_b.snapshot()["spent_by_identity"] == {"ip-a": 10, "ip-b": 1}

    def test_global_budget_across_instances(self, db_path: str) -> None:
        clock, _ = clock_at(2026, 12, 6)
        worker_a = SqliteDailyQuota(per_identity=10, global_budget=25, clock=clock, path=db_path)
        worker_b = SqliteDailyQuota(per_identity=10, global_budget=25, clock=clock, path=db_path)

        for _ in range(10):
            worker_a.try_spend("ip-a")
        for _ in range(10):
            worker_b.try_spend("ip-b")
        # global budget 25 shared: 20 spent, ip-c gets 5 then the wall
        assert worker_b.budget_left() == 5
        for _ in range(5):
            assert worker_a.try_spend("ip-c").allowed
        assert worker_b.try_spend("ip-c").reason == "budget"

    def test_state_persists_across_restart(self, db_path: str) -> None:
        clock, _ = clock_at(2026, 12, 6)
        worker = SqliteDailyQuota(clock=clock, path=db_path)
        worker.try_spend("ip-a")
        # simulated server restart: a brand-new instance on the same file
        fresh = SqliteDailyQuota(clock=clock, path=db_path)
        assert fresh.snapshot()["global_spent"] == 1
        assert fresh.peek("ip-a") == 9


class TestAtomicUnderRace:
    def test_threads_never_overspend(self, db_path: str) -> None:
        clock, _ = clock_at(2026, 12, 6)
        quota = SqliteDailyQuota(per_identity=100, global_budget=20, clock=clock, path=db_path)
        # 16 concurrent spenders race for 20 budgeted messages —
        # exactly 20 may win, never 21.
        with ThreadPoolExecutor(max_workers=16) as pool:
            decisions = list(pool.map(lambda _: quota.try_spend("ip-shared"), range(32)))
        assert sum(1 for d in decisions if d.allowed) == 20
        assert quota.snapshot()["global_spent"] == 20

    def test_distinct_identities_race_correctly(self, db_path: str) -> None:
        clock, _ = clock_at(2026, 12, 6)
        quota = SqliteDailyQuota(per_identity=2, global_budget=200, clock=clock, path=db_path)
        with ThreadPoolExecutor(max_workers=8) as pool:
            decisions = list(
                pool.map(lambda i: quota.try_spend(f"ip-{i}"), range(8)),
            )
        assert all(d.allowed for d in decisions)
        view = quota.snapshot()
        assert view["global_spent"] == 8
        assert all(spent == 1 for identity, spent in view["spent_by_identity"].items())


class TestDayRoll:
    def test_roll_clears_shared_file(self, db_path: str) -> None:
        clock, moment = clock_at(2026, 12, 6)
        quota = SqliteDailyQuota(clock=clock, path=db_path)
        for _ in range(3):
            quota.try_spend("ip-a")

        moment["now"] = datetime(2026, 12, 7, 12, tzinfo=TEHRAN)
        view = quota.snapshot()
        assert view["day_fa"] == "1405/09/16"
        assert view["global_spent"] == 0 and view["spent_by_identity"] == {}
        assert quota.try_spend("ip-a").allowed  # a new day, a fresh quota

        # old-day rows are actually gone from the file, not just unread
        import sqlite3

        with closing(sqlite3.connect(db_path)) as conn:
            rows = conn.execute("SELECT day, spent FROM quota").fetchall()
        assert len(rows) == 2 and all(row[0] == "1405/09/16" for row in rows)

    def test_missing_directory_is_created(self, tmp_path) -> None:
        clock, _ = clock_at(2026, 12, 6)
        path = str(tmp_path / "nested" / "dir" / "quota.db")
        quota = SqliteDailyQuota(clock=clock, path=path)
        assert quota.try_spend("ip-a").allowed
        assert os.path.exists(path)
