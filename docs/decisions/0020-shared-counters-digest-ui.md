# ADR 0020 — Shared counters for multi-worker hosts, and the digest UI

- Status: accepted
- Date: 2026-12-05
- Scope: `SqliteDailyQuota` (core 0.9.0), `SqliteSlidingWindowRateLimiter`
  (api 0.13.0), PWA digest card

## Context

v1.6.0's roadmap items were "shared multi-replica counters (only if a
deployment needs them)" and "digest subscriptions UI in the PWA". The
conditional was honest: shared infrastructure should not be built
speculatively. But there IS a real deployment mode where the current
stores silently break the promise: `uvicorn --workers 4`. Each worker
keeps its own counters, so «۱۰ پیام در روز» becomes 40/day and 120/min
becomes 480/min — the quota page even says the numbers are in-process,
but nobody reading the dashboard can see the multiplication.

## Decision

1. **One SQLite file, chosen by env, default unchanged.**
   `NASIM_SHARED_STATE_DB=/path/state.db` switches both stores to
   SQLite-backed implementations (`SqliteDailyQuota`, `SqliteSlidingWindowRateLimiter`)
   that subclass the existing ones and keep the exact public surface —
   the API layer picks from config, nothing above cares. Unset ⇒ the
   in-process stores, zero new I/O.

   - Atomicity: every mutation is one `BEGIN IMMEDIATE` transaction —
     the cross-process read-modify-write race is serialized by SQLite,
     so a budget can never be overspent. Threads proved it: the test
     suite races 32 spends onto a 20 budget and demands exactly 20.
     (The tests caught a real bug here: a single shared connection is
     not thread-safe under uvicorn's handler thread pool — every
     operation now opens its own connection and closes it.)
   - Clock: the SQLite limiter uses wall time (`time.time()`), not
     `time.monotonic()` — monotonic epochs differ per process, and a
     shared file needs one clock.
   - Scope is "one host, honestly": workers must share the volume.
     Multi-host needs a real server (Redis) — explicitly NOT supported,
     and the docs say so instead of pretending.

2. **Digest subscriptions get a settings card, still NASIM-free.**
   `digestCard()` writes ONE row into the user's own Supabase
   (`nasim_digest_subscriptions` — renamed from `digest_subscriptions`
   to match the `nasim_*` table convention of prefs/push; a one-line
   `ALTER TABLE … RENAME` migrates 1.5.0 setups). The card mirrors
   pushCard's states: not signed in ⇒ an honest hint, no fake form.
   Cities are the favorites (≤4, resolved via `/cities` like push);
   the pure validation/error-mapping lives in `digest.js`
   (`NasimDigest.buildRow`/`mapError`), the REST upsert/delete in
   `sync.js` — all pinned by `scripts/test_digest_ui.mjs`, including
   the PGRST205 table-missing case pointing at the setup guide.

## Consequences

- Test totals: 486 pytest (core 310 · api 114 · MCP 46 · client 16) +
  20 Deno + 9 voice + 8 digest-UI + 8 client-js + 33 JS contract tests.
- The operator dashboard keeps working on the SQLite store unchanged
  (`snapshot()` reads the same window/quota tables).
- SQLite write cost per request is the price of correctness on a
  multi-worker host; on the default in-memory path nothing changes.
- Next candidates stay honest and conditional: a PWA-level shared-host
  docs page, per-worker visibility in `/internal/stats` (worker count)
  if a deployment ever shows the multiplication again.
