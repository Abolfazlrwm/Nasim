# HTTP API (nasim-api)

The FastAPI service that backs the future PWA: **read-only v1** over
everything NASIM knows — cities, weather, air quality, decisions,
poetry and the daily brief. Persian-first: Persian descriptions in the
OpenAPI docs, Persian values, Persian error bodies with `hint_fa`.

## Run

```bash
uv sync
uv run uvicorn nasim_api.app:app --reload   # http://localhost:8000/docs
```

Or with the console script (`NASIM_HOST`, `NASIM_PORT`,
`NASIM_CORS_ORIGINS` configurable):

```bash
uv run nasim-api
```

Interactive OpenAPI docs live at `/docs`; `/healthz` is the liveness
probe and `/` returns the service card in Persian.

## The endpoints (16, all GET)

| Domain | Endpoints |
| --- | --- |
| Cities | `/v1/cities?q=...&limit=` (fuzzy Persian search), `/v1/cities/{name}?province=` |
| Weather | `/v1/weather/{name}?days=1..16` — current + forecast |
| Air | `/v1/air-quality/{name}` (US-EPA), `/v1/air-advice/{name}?group=respiratory` |
| Decisions | `/v1/decisions/should-i/{name}?activity=`, `/v1/decisions/what-to-wear/{name}`, `/v1/decisions/compare?a=...&b=...` |
| Brief | `/v1/daily-brief/{name}?group=&day=YYYY-MM-DD&include_text=true` |
| Poetry | `/v1/poetry/fal?seed=`, `/v1/poetry/search?q=`, `/v1/poetry/poem-of-the-day?day=`, `/v1/poetry/ghazals/{number}`, `/v1/poetry/weather-poem/{name}` |
| Meta | `/`, `/healthz` |

## Persian labels on the wire

Core enums carry `label_fa`, and the API serializes them as objects —
stable code plus Persian display label (ADR 0010):

```json
{
  "condition": {"value": "clear", "label_fa": "صاف"},
  "category": {"value": "good", "label_fa": "خوب", "color_hex": "#00e400"}
}
```

`Pollutant` stays a plain code (it is a dict key in `pollutants_ug_m3`)
and its Persian label ships as `dominant_pollutant_fa`.

## Errors

Persian, structured, actionable:

```json
{
  "detail": {
    "code": "city_not_found",
    "message_fa": "شهری با نام «ناشناخته‌آباد» پیدا نشد",
    "hint_fa": "با /v1/cities?q=... نام شهر را جست‌وجو کنید"
  }
}
```

Unknown city → 404, bad parameters → 400, upstream (Open-Meteo)
failure → 502.

## Tests and container

The API suite (32 tests) runs fully offline — providers are replaced
with `dependency_overrides` and mapping fakes. `packages/api/Dockerfile`
builds a two-stage uv image (`uv sync --frozen --no-dev --no-editable`);
the non-editable install is verified, the image build itself is not
CI-tested yet (no Docker daemon in CI). See ADR 0010 for the full
reasoning, including why there is no auth/rate limiting before the
Supabase-backed v0.7.0.
