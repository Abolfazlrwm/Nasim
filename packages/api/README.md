# nasim-api

HTTP API of **NASIM (نسیم)** — Persian weather, air quality and Hafez
poetry, built with FastAPI on top of `nasim-core`.

- **Read-only v1**: cities (fuzzy Persian search), weather + 16-day
  forecast, US-EPA air quality with group-aware advice, the decision
  engine (`should-i`, `what-to-wear`, `compare`), the composed daily
  brief, and the full Hafez experience (fal, couplet search, poem of
  the day, ghazal lookup, weather matching).
- **Persian-first**: Persian descriptions in OpenAPI, Persian values,
  and Persian error bodies (`{"detail": {"code", "message_fa",
  "hint_fa"}}`).
- **Honest labels everywhere** — AQI responses always say they are a
  model estimate, not a ground station.
- **Stateless and privacy-first**: no database, no usage history;
  upstream calls only to Open-Meteo (TTL-cached).

## Run

```bash
uv sync                       # workspace install
uv run uvicorn nasim_api.app:app --reload   # http://localhost:8000/docs
```

Or the console script (`NASIM_HOST`/`NASIM_PORT` configurable):

```bash
uv run nasim-api
```

CORS origins come from `NASIM_CORS_ORIGINS` (comma-separated, default
`*`).

## Install

```bash
uvx --from "nasim-api @ git+https://github.com/Abolfazlrwm/Nasim#subdirectory=packages/api" nasim-api
```

See the [repository](https://github.com/Abolfazlrwm/Nasim) for the
bilingual README, the docs site, ADRs and the API guide page.
