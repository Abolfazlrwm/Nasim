# ADR 0016 — Multi-city digest subscriptions (one row per device+city)

- Status: accepted
- Date: 2026-12-05
- Scope: `supabase/functions/nasim-push/`, PWA push card, subscription
  SQL; plus the v1.2.0 scope corrections documented at the end

## Context

v1.1.0 gave every device exactly one push brief: the subscription row
carried a single city (the current one). Users who follow several
cities — family elsewhere, air quality in another town — asked for a
morning digest that covers more than one place, without turning into a
notification storm (one push per city would stack three notifications
at :05 every morning on one device).

## Decision

**One row per (endpoint, city), one digest per device.**

- The subscription table's primary key becomes `(endpoint, city_id)`;
  a device stores up to three city rows (its first three favorites, or
  the current city as fallback) and re-writes its own set
  (delete-then-upsert) whenever the favorites change.
- The Edge Function groups rows by endpoint (`groupByEndpoint`),
  fetches every city's data, and `buildMultiBrief` builds ONE
  notification: one information line per city, **worst AQI first**
  (ties keep input order), then at most two advisories taken from the
  worst city only. One city delegates exactly to `buildBrief`.
- Expired devices (push service answers 404/410) delete every row of
  that endpoint in one go.

The composite key rides on PostgREST upsert semantics unchanged —
`Prefer: resolution=merge-duplicates` now deduplicates on the pair, so
`saveSubscription` needed no protocol change.

## Consequences

- One honest gap: delete-then-upsert leaves a seconds-wide window with
  no rows — acceptable for a personal-scale daily digest, and much
  simpler than diffing; noted in the PWA code.
- v1.1.0 projects upgrade with two ALTER statements in
  `supabase/push-migration.sql` and one device re-subscribe.
- The digest's payload is now the full note JSON — this fixes a real
  v1.1.0 bug found while building the glue tests (below).

## Scope corrections recorded for v1.2.0

- **"Edge rate limiting" was already shipped.** The v1.2.0 roadmap
  listed it, but `SlidingWindowRateLimiter` + `trust_proxy` +
  Persian 429 with `Retry-After` have been part of the API since the
  v0.4.0 hardening phase, fully tested. Nothing to build; the roadmap
  line moves to "multi-replica notes" (the in-process limiter is
  per-worker by design and documented as such).
- **The push glue is now EXECUTED offline.** v1.1.0 only `deno check`ed
  it. `handleRequest` was refactored to take every dependency as a
  parameter (env, supabase client factory, fetch, now), and
  `tests/deno/index_test.ts` runs the whole pipeline under real Deno
  with mocked Open-Meteo, a fake push service, and full payload
  decryption. Building these tests immediately **caught a real bug**:
  the function sent the brief's body as bare text while the service
  worker parses `event.data.json()` — so every v1.1.0 notification
  rendered the fallback text instead of the actual brief. The payload
  is now `JSON.stringify(note)` and a decrypting test pins title,
  body and grouping forever.
- **`nasim-client` 0.1.0** (the third roadmap item): a dependency-free
  Python client hand-written against the OpenAPI contract, with an
  in-process ASGI transport plus one real-socket test. Contract tests
  assert every client method targets a live OpenAPI operation, so a
  moved route fails the client before it fails any caller.
