# ADR 0010 — FastAPI service as the Phase-2 gateway

- Status: accepted
- Date: 2026-12-04
- Scope: `packages/api` (nasim-api), CI, docs

## Context

Phase 1 closed with a library and an MCP server. Phase 2 adds a web
PWA for multi-user morning cards; it needs an HTTP API as its backend.
The service must keep the NASIM rules: Persian-first output, honest
labels, privacy-first statelessness, and thin adapters over the core
(ADR 0001's layered architecture).

## Decisions

### 1. `nasim-api` — a thin FastAPI adapter over the core

New workspace package `packages/api` (`nasim-api` 0.6.0) with
`fastapi>=0.115` and `uvicorn[standard]>=0.32`. The app factory
(`build_app()`) composes routers, CORS and error handlers; providers
and repositories come from `nasim_api.deps` as FastAPI dependencies —
tests replace them with `dependency_overrides` and run fully offline.

### 2. Persian enums on the JSON wire

Core `StrEnum`s carry `label_fa`; on the wire they now serialize as
``{"value": ..., "label_fa": ..., "color_hex"/"range_label_fa"?}`` via
a shared `FaLabeledEnum` mixin (pydantic `after_validator` +
`plain_serializer_function_ser_schema(when_used="json")`). Validation
schemas and OpenAPI enums are unchanged; Python behaviour is unchanged.
`Pollutant` stays a plain `StrEnum` (it is a dict key in
`pollutants_ug_m3`; keys must stay strings) — its Persian label ships
as the computed field `AirQuality.dominant_pollutant_fa`.

### 3. Read-only v1, no database yet

16 GET endpoints: cities (2), weather (1), air quality + advice (2),
decisions (3), daily brief (1), poetry (5), meta (2). Errors are
Persian JSON bodies (`{"detail": {code, message_fa, hint_fa}}`):
unknown city → 404 with a search hint, bad parameters → 400, upstream
failure → 502. No auth, no rate limiting and no persistence in v0.6.0 —
they belong with the Supabase-backed multi-user service (v0.7.0), and
the ADR will be updated when they land. CORS is env-configurable
(`NASIM_CORS_ORIGINS`, default `*` for a public read-only API).

### 4. Packaging and deployment

The release workflow builds `nasim-api` artifacts automatically (it is
a workspace member). `packages/api/Dockerfile` is a two-stage
uv-based image with `uv sync --frozen --no-dev --no-editable`; the
non-editable install was verified in an isolated venv (bundled
datasets resolve from site-packages). The image build itself is not
CI-tested — no Docker daemon in the project CI yet.

## Consequences

- The PWA (v0.7.0) gets a ready backend with typed responses and
  Persian labels, without touching core or MCP.
- The `FaLabeledEnum` mixin benefits every future consumer of core
  models (dashboard widgets, exports).
- The `fakes`/`test_poetry` module-name collisions across test dirs
  were resolved by unique basenames (`api_fakes.py`,
  `test_poetry_routes.py`).
