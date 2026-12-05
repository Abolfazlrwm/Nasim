# ADR 0014 — Accounts without an account server: user-owned Supabase

- Status: accepted
- Date: 2026-12-05
- Scope: PWA (`sync.js`, settings card), docs, no API change

## Context

v1.0.0 was planned as "accounts + cloud sync". Two constraints shaped
the design:

1. The NASIM API is stateless by philosophy (privacy-first, no
   accounts, no server-side prefs — PRIVACY.md promised it since
   v0.7.0). Adding a user table + auth to our FastAPI service would
   turn a weather service into an identity provider, with all the
   abuse-surface and compliance weight that implies.
2. The maintainer has no Supabase project provisioned in the dev
   environment, so any solution must be *verifiable offline* (no
   live-service test) and *provisionable by the user* without ever
   sending us a secret.

## Decision

**The user's cloud is the user's own.** The PWA connects to a Supabase
project the user creates (free tier), entered in settings as the
project URL + anon key — both public-safe because a mandatory RLS
policy set (`auth.uid() = user_id` on every access path) fences each
row to its owner. The NASIM API is untouched: no endpoint, no schema,
no identity ever crosses it.

Supporting decisions:

- **Plain `fetch`, no supabase-js**: two auth endpoints and one
  PostgREST upsert is the whole surface; a CDN SDK would violate the
  no-dependency rule and the offline-first cache. `sync.js` is
  transport-only (signup/login/refresh/pull/push) and dual-runs in
  Node, so `scripts/test_sync_client.mjs` pins the contract — auth
  paths, merge header, refresh-on-expiry, Persian error mapping — with
  a fake router. That is what makes "untested against the live
  service" an honest, managed risk: the *protocol* is tested; only the
  remote instance is the user's.
- **Merge policy lives in app.js, not the transport**: cloud wins for
  synced keys (group, favorites, thresholds, last city); theme and
  notification state never sync (device-personal). A fresh account is
  seeded from the device; every save pushes a debounced merge.
- **Failure is silent and local-first**: offline or dead session
  leaves the app exactly as usable; a dirty flag surfaces in the card
  («تغییرات ارسال‌نشده دارید») instead of nagging banners.
- **Server web push stays out of v1.0.0**: sending pushes needs a
  scheduler holding VAPID keys + subscriptions; that is a v1.1
  Supabase-Edge-Function exercise, not something to half-ship here.

## Consequences

- No change to `nasim-api` (stays 0.9.0); root version alone marks the
  milestone. 389 API tests + 11 transport tests.
- A guide (`docs/supabase-setup.md`) walks the user through the exact
  SQL and warns in two languages that `service_role` must never enter
  a browser.
- The connection values (URL + anon key) live in localStorage, not
  synced — a new device re-enters them, which keeps account takeover
  via a synced blob from also leaking the cloud endpoint.
- If Supabase changes its auth API shape, the node contract test fails
  on the pinned paths first — the fallback is the app, still perfect,
  offline.
