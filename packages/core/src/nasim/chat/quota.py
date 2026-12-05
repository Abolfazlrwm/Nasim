"""Daily chat quota — the «۱۰ پیام در روز» promise, enforced server-side.

The counter lives in the process (the same honesty scope as the API's
sliding-window rate limiter): restarting the server resets it, and a
multi-replica deployment has per-replica counters. This is documented
behavior for a free-tier personal service, not a bug — the hard protect
is the *global daily budget* plus the provider's own free-tier caps.

The quota day is a **Tehran Jalali day** (e.g. «۱۴۰۵/۰۹/۱۴»), so the
reset happens at local midnight, not UTC.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from nasim.calendar_fa.jalali import gregorian_to_jalali

TEHRAN = ZoneInfo("Asia/Tehran")

DEFAULT_PER_IDENTITY = 10
DEFAULT_GLOBAL_BUDGET = 200


def _default_clock() -> datetime:
    return datetime.now(TEHRAN)


@dataclass(slots=True, frozen=True)
class QuotaDecision:
    allowed: bool
    remaining: int  # identity quota left (0 when refused)
    day_fa: str
    reason: str  # "ok" | "identity" | "budget"


class DailyQuota:
    """In-memory per-identity and global daily counters on a Jalali day."""

    def __init__(
        self,
        per_identity: int = DEFAULT_PER_IDENTITY,
        global_budget: int = DEFAULT_GLOBAL_BUDGET,
        *,
        clock: Callable[[], datetime] = _default_clock,
    ) -> None:
        self.per_identity = per_identity
        self.global_budget = global_budget
        self._clock = clock
        self._day_fa = ""
        self._identity: dict[str, int] = {}
        self._global = 0

    def day_fa(self) -> str:
        """The Jalali day key, e.g. 1405/09/14 — new day ⇒ fresh counters."""
        now = self._clock()
        value = gregorian_to_jalali(now.astimezone(TEHRAN).date())
        return f"{value.year}/{value.month:02d}/{value.day:02d}"

    def _roll_day(self) -> None:
        day = self.day_fa()
        if day != self._day_fa:
            self._day_fa = day
            self._identity.clear()
            self._global = 0

    def try_spend(self, identity: str) -> QuotaDecision:
        """Consume one message if the identity and the day budget allow."""
        self._roll_day()
        day = self._day_fa
        if self._global >= self.global_budget:
            return QuotaDecision(False, 0, day, "budget")
        used = self._identity.get(identity, 0)
        if used >= self.per_identity:
            return QuotaDecision(False, 0, day, "identity")
        self._identity[identity] = used + 1
        self._global += 1
        return QuotaDecision(True, self.per_identity - used - 1, day, "ok")

    def peek(self, identity: str) -> int:
        """Quota left for an identity, without spending."""
        self._roll_day()
        return max(0, self.per_identity - self._identity.get(identity, 0))

    def budget_left(self) -> int:
        self._roll_day()
        return max(0, self.global_budget - self._global)

    def snapshot(self) -> dict[str, object]:
        """Read-only view for the operator dashboard (v1.5.0).

        Identities come out RAW — the API layer masks them before any
        byte leaves the process. Spending nothing, changing nothing.
        """
        self._roll_day()
        return {
            "day_fa": self._day_fa,
            "global_spent": self._global,
            "global_budget": self.global_budget,
            "spent_by_identity": dict(self._identity),
        }


SQLITE_GLOBAL = "GLOBAL"


class SqliteDailyQuota(DailyQuota):
    """The same quota, one SQLite file: shared across processes.

    ``uvicorn --workers 4`` turns the in-process «۱۰ پیام در روز» into
    40/day without anyone deciding so — each worker keeps its own
    counters. This store puts the counters in a single SQLite file so
    every worker (and restart) sees the same day. The honesty scope
    widens from "one process" to "one host": replicas must share the
    volume; multi-host needs a real server (Redis) and is explicitly
    NOT supported — documented, not hidden (ADR 0020).

    Every mutation runs in a ``BEGIN IMMEDIATE`` transaction: the
    read-modify-write race between processes is serialized by SQLite,
    so the budget can never be overspent. Same public surface as
    :class:`DailyQuota` — the API layer picks the store from env, code
    above does not care which.
    """

    def __init__(
        self,
        per_identity: int = DEFAULT_PER_IDENTITY,
        global_budget: int = DEFAULT_GLOBAL_BUDGET,
        *,
        clock: Callable[[], datetime] = _default_clock,
        path: str,
    ) -> None:
        super().__init__(per_identity, global_budget, clock=clock)
        self._path = path
        parent = Path(path).expanduser().parent
        if str(parent):
            parent.mkdir(parents=True, exist_ok=True)
        conn = self._open()  # WAL is persistent; set it once at creation
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS quota"
                " (day TEXT NOT NULL, bucket TEXT NOT NULL, spent INTEGER NOT NULL,"
                " PRIMARY KEY (day, bucket))"
            )
        finally:
            conn.close()

    def _open(self) -> sqlite3.Connection:
        """A fresh per-operation connection.

        The shared sqlite3 connection is not thread-safe and uvicorn
        runs sync handlers in a thread pool — every method opens its
        own connection and closes it. For a few hundred quota ops a
        day this costs nothing; correctness is the feature here.
        """
        conn = sqlite3.connect(self._path, timeout=10, isolation_level=None)
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def try_spend(self, identity: str) -> QuotaDecision:
        """Atomic spend: day roll, budget check and increment in one tx."""
        conn = self._open()
        try:
            conn.execute("BEGIN IMMEDIATE")
            day = self.day_fa()
            conn.execute("DELETE FROM quota WHERE day != ?", (day,))
            global_row = conn.execute(
                "SELECT spent FROM quota WHERE day = ? AND bucket = ?",
                (day, SQLITE_GLOBAL),
            ).fetchone()
            global_spent = global_row[0] if global_row else 0
            if global_spent >= self.global_budget:
                conn.execute("COMMIT")
                return QuotaDecision(False, 0, day, "budget")
            used = conn.execute(
                "SELECT spent FROM quota WHERE day = ? AND bucket = ?",
                (day, identity),
            ).fetchone()
            used = used[0] if used else 0
            if used >= self.per_identity:
                conn.execute("COMMIT")
                return QuotaDecision(False, 0, day, "identity")
            for bucket in (SQLITE_GLOBAL, identity):
                conn.execute(
                    "INSERT INTO quota (day, bucket, spent) VALUES (?, ?, 1)"
                    " ON CONFLICT (day, bucket) DO UPDATE SET spent = spent + 1",
                    (day, bucket),
                )
            conn.execute("COMMIT")
            return QuotaDecision(True, self.per_identity - used - 1, day, "ok")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def peek(self, identity: str) -> int:
        conn = self._open()
        try:
            day = self.day_fa()
            used = conn.execute(
                "SELECT spent FROM quota WHERE day = ? AND bucket = ?",
                (day, identity),
            ).fetchone()
        finally:
            conn.close()
        return max(0, self.per_identity - (used[0] if used else 0))

    def budget_left(self) -> int:
        conn = self._open()
        try:
            day = self.day_fa()
            row = conn.execute(
                "SELECT spent FROM quota WHERE day = ? AND bucket = ?",
                (day, SQLITE_GLOBAL),
            ).fetchone()
        finally:
            conn.close()
        return max(0, self.global_budget - (row[0] if row else 0))

    def snapshot(self) -> dict[str, object]:
        conn = self._open()
        try:
            day = self.day_fa()
            rows = conn.execute(
                "SELECT bucket, spent FROM quota WHERE day = ?",
                (day,),
            ).fetchall()
        finally:
            conn.close()
        return {
            "day_fa": day,
            "global_spent": next((int(s) for b, s in rows if b == SQLITE_GLOBAL), 0),
            "global_budget": self.global_budget,
            "spent_by_identity": {b: int(s) for b, s in rows if b != SQLITE_GLOBAL},
        }


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()
