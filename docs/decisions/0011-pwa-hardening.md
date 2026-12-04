# ADR 0011 — Production hardening and the local-first PWA

- Status: accepted
- Date: 2026-12-04
- Scope: `packages/api` (nasim-api 0.7.0), repository hygiene, docs

## Context

v0.6.0 shipped a functional read-only API. The next roadmap step is
the web experience ("multi-user PWA"), and the maintainer asked for a
more professional surface overall: production-grade protection, better
operability, and a real frontend — without breaking the project rules
(Persian-first, honest labels, privacy-first, no database yet).

## Decisions

### 1. Hardening first (no new infrastructure)

Everything is dependency-free or first-party:

- **Rate limiting** — in-memory sliding window per client
  (`NASIM_RATE_LIMIT_MAX`, default 120/min; `0` disables), Persian 429
  body with `retry_after_s` and `Retry-After` header. `trust_proxy`
  (default off) selects the first `X-Forwarded-For` hop; per-instance
  limits stay honest until a real edge exists (documented in
  SECURITY.md).
- **Request correlation** — every request gets `X-Request-ID`
  (inbound value honored), echoed in every error body and in one
  structured log line (JSON in `NASIM_ENVIRONMENT=prod`, human in
  dev). Probes, docs and static assets are exempt.
- **Defensive headers + GZip** — `X-Content-Type-Options`,
  `X-Frame-Options: DENY`, `Referrer-Policy`; `GZipMiddleware`
  from 1 KiB.
- **Typed config** — `Settings` (pydantic-settings, `NASIM_` prefix)
  replaces scattered `os.getenv`; tests construct `Settings(...)`
  directly.
- **Persian error upgrade** — validation errors are translated field
  by field (`{"field", "message_fa", "msg_en"}`) with Persian digits;
  unknown routes/methods get Persian bodies with a `/docs` hint;
  OpenAPI gains stable `operation_id`s.

### 2. The PWA is local-first, no accounts (yet)

`packages/api/src/nasim_api/frontend/` is a build-free vanilla PWA
(single HTML shell, hash routing, seven views: home, forecast, daily
brief, fal, poem search, compare, settings) served by the API at `/`
(`/about` keeps the JSON service card; `NASIM_FRONTEND_DIR=""` runs
headless). The service worker caches the shell offline-first and
`/v1` responses network-first; the UI shows a visible stale-data
banner instead of silently serving old weather. Preferences (sensitive
group, theme, favorite cities) live in **localStorage only**.

This is deliberately **not** "multi-user with accounts": there is no
Supabase project to provision in this environment, and writing
untestable auth code would be worse than deferring it. v0.7.0 is
honest: one service, many anonymous users, device-local preferences.
Accounts + cloud sync move to v0.8.0 and need an ADR of their own
(Supabase Postgres/Auth, RLS, account deletion per PRIVACY.md).

### 3. Frontend discipline

No build chain (the project's zero-tooling philosophy): one CSS file
with light/dark themes and clamp()-based fluid sizing, one JS file,
RTL by default, vendored **Vazirmatn** webfonts with their OFL license
file, Pillow-generated icons (192/512/maskable) + hand-written SVG
favicon, a JSON manifest, and honest disclaimers on every data view.
The frontend ships inside the wheel (`nasim_api/frontend`) and is
covered by API tests (shell is RTL, manifest valid, SW strategy,
assets present).

### 4. Repository hygiene

CONTRIBUTING.md, issue templates (bug/feature, Persian), a PR
checklist, CODEOWNERS, SECURITY.md refreshed for the new hardening
(72-hour acknowledgement, deployment notes on `trust_proxy`) and a
.dockerignore sized to the API image build context.

## Consequences

- The service is demonstrable end-to-end (`uv run nasim-api` → install
  the PWA) and deployable headless behind a proxy.
- v0.8.0 must deliver: Supabase provisioning, accounts/sync, edge
  rate limiting, and locking `NASIM_CORS_ORIGINS` to the real origin.
- The stale-data banner and honest labels set the tone for future
  features (alerts in Phase 3 must respect the same honesty).
