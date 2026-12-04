# ADR 0012 — The alert engine and client-side notifications

- Status: accepted
- Date: 2026-12-04
- Scope: `nasim-core` 0.5.0 (`nasim.alerts`), `nasim-api` 0.8.0,
  `nasim-mcp` 0.6.0, PWA

## Context

Phase 3 of the roadmap starts with alerts (هشدارها). The project rules
constrain the design: read-only, privacy-first, no accounts yet, and
every output honestly labeled. Supabase-backed accounts (and therefore
server-push notifications) still lack a provisionable project in this
environment — they stay planned for v0.9.0.

## Decisions

### 1. A pure threshold engine in the core

`nasim.alerts.evaluate_alerts(current, daily, air, thresholds, group)`
is a pure function: no network, no clock, no state. Each rule (heat,
cold, wind, UV, heavy rain, thunderstorm, snow, fog, air quality)
fires at most one alert, and the list is sorted most-urgent-first.
Default thresholds cite public reference scales and are documented on
`AlertThresholds` (US EPA AQI 151/201/301, WHO UV 8/11, Beaufort-like
wind bands ~50/~70 km/h, apparent temperature 40/45 °C and −5/−15 °C,
20/50 mm daily rain). Thresholds are a frozen, overridable model, so
future per-user customization needs no engine change.

### 2. Group-aware air alerts, but no invented severity

At AQI ≥ 101 (USG) only members of sensitive groups get a CAUTION
alert; the general public gets no alert at that level (the existing
advice endpoint already covers it). Missing data (no AQI value, no UV
forecast) skips the rule — the engine never invents inputs.

### 3. One endpoint, one tool, PWA banners

- API: `GET /v1/alerts/{name}?group=&province=` returns
  `{city, alerts[], count, note_fa, disclaimer_fa}` — the disclaimer is
  part of the payload and cannot be dropped by consumers.
- MCP: `get_alerts` (17th tool) mirrors the endpoint with Persian keys.
- PWA: the home view renders severity-colored banners above the city
  cards and shows nothing at all when the city is calm — silence is
  honest. If the server predates `/v1/alerts`, the view degrades
  quietly.

### 4. Notifications are client-side only (honest scope)

The PWA can request the browser Notification permission and, when the
app is open, fires **one notification per city per day** for
warning/danger alerts (throttled in localStorage). There is no server
push, no subscription stored anywhere — and the settings card says so
explicitly («اعلان فقط وقتی نسیم باز است می‌آید»). Real push requires
accounts (v0.9.0); pretending otherwise would be dishonest.

### 5. Service-worker cache bump

Shell/data cache names moved to `nasim-shell-v2`/`nasim-data-v2` so
existing installs fetch the new JS instead of living on v0.7.0 assets
forever.

## Consequences

- The alert path is fully testable offline (26 core unit tests, 10 API
  route tests, 6 MCP tool tests) and adds zero network dependencies.
- v0.9.0 (accounts) can layer on: per-user thresholds, alert history
  (with a fal-style honest retention note), and real web push — all
  built on the same engine, which needs no change.
- Thresholds are generic, not Iran-Metrology-Organization official:
  the disclaimer says so in Persian on every surface.
