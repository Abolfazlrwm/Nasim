# ADR 0021 — Worker visibility: declared, live, and the honest advisory

- Status: accepted
- Date: 2026-12-05
- Scope: `/internal/stats` + `/internal/dashboard` (api 0.14.0),
  `NASIM_WORKERS`, limiter heartbeat

## Context

ADR 0020 added shared counters behind `NASIM_SHARED_STATE_DB`, but its
own honesty scope exposed a remaining blind spot: on the default
in-process path, `uvicorn --workers 4` still multiplies the «۱۰ پیام
در روز» quota and the 120/min cap silently. The dashboard could not
see what it does not measure — no endpoint reported which process
answered, how many were running, or that multiplication was happening.

## Decision

Make the multiplication visible instead of measurable-by-luck:

1. **PID of the answering process** in `/internal/stats`
   (`process.pid`). One dashboard response comes from exactly one
   worker behind the shared socket; a pid that flips between refreshes
   IS the multi-worker signal.

2. **Declared workers** (`NASIM_WORKERS`, config `workers`, validated
   1–256, fail-fast on garbage). The dashboard cannot count processes
   it cannot see — so the operator declares, and the dashboard speaks
   on that declared basis. This is deliberately NOT an auto-detection:
   pretending to know would be the opposite of the honesty we sell.

3. **The advisory**: when `workers > 1` and counters are still
   in-process, `/internal/stats` carries `advisory_fa` — «شمارنده‌ها
   درون‌فرآیندی‌اند و با ۴ worker سهمیه‌ی ۱۰ پیام در روز به همان تعداد
   ضرب می‌شوند — برای شمارنده‌ی مشترک NASIM_SHARED_STATE_DB را تنظیم
   کنید» — rendered as the dashboard's warn banner. Persian digits in
   the Persian sentence. Setting the shared DB silences it: sharing
   on ⇒ no multiplication.

4. **Live workers via heartbeat, only where knowable.** The SQLite
   limiter writes a per-instance heartbeat key (`worker:<id12>`) into
   `state_meta` — piggybacked into the same `BEGIN IMMEDIATE`
   transaction as every hit, plus on every stats call. `live_workers`
   counts keys seen in the last 60 s; stale ids expire with the
   window, so nothing grows. The in-memory limiter reports `None` —
   «نامشخص — درون‌فرآیندی» — because claiming a number it cannot know
   would be dishonest. One heartbeat id per limiter instance, built
   once per worker at startup: instance ≈ process.

## Consequences

- Test totals: 495 pytest (core 310 · api 123 · MCP 46 · client 16) +
  20 Deno + 9 voice + 8 digest-UI + 8 client-js + 33 JS contract tests.
- The heartbeat costs one upsert inside an existing transaction on the
  shared path; the in-memory default gains zero I/O and a `None`.
- `docs/deploy-workers.md` is the operator-facing page: what
  multiplies, how to see it, systemd/Docker examples (including the
  `--scale` = multi-host trap), post-deploy checklist.
- Next candidates stay conditional: nothing speculative on the map;
  v1.8.0+ is feedback-driven.
