# ADR 0002 — Open-Meteo as the primary weather/AQI provider

- Status: accepted
- Date: 2026-12-03
- Scope: data sources

## Context

NASIM needs weather and air quality for Iranian cities on a 100%-free
stack, deployable to Vercel serverless, and reachable from Iran.

## Decision

- Default provider: **Open-Meteo** for both weather (`api.open-meteo.com`)
  and air quality (`air-quality-api.open-meteo.com`).
- Reasons: no API key, no cost for non-commercial use, global availability
  (works from Vercel), documented OpenAPI spec we verified variable-by-variable,
  and a US-EPA `us_aqi` we can use directly with honest labeling.
- IRIMO stays an **optional** local provider (Iran-only IPs, undocumented,
  unofficial) behind the same interface, disabled by default; it must never
  be a hard dependency (see docs/data-sources.md).

## Consequences

- All call-sites depend on protocols, never on Open-Meteo directly.
- The free tier is non-commercial: if NASIM ever becomes commercial, we must
  either move to a paid/alternative source or negotiate terms (new ADR).
- AQI is always presented as a model estimate.
