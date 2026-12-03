# Architecture

NASIM is a uv-workspace monorepo. The core is a pure Python library that
knows nothing about HTTP frameworks or MCP; every other surface is a thin
adapter over it.

```
nasim/
├── packages/
│   ├── core/                  # nasim-core: cities, weather, aqi (+ poetry,
│   │   │                      #   calendar_fa, advice, brief, text_fa later)
│   │   ├── src/nasim/         # pure Python, no web deps, PyPI-ready
│   │   └── tests/             # fixtures only; no live services
│   ├── mcp/                   # nasim-mcp: FastMCP server (v0.4.0)
│   └── api/                   # FastAPI app as Vercel function (v0.6.0)
├── web/                       # Next.js PWA (Phase 2)
├── tools/                     # reproducible data build scripts
├── docs/                      # architecture, data-sources, decisions/
└── .github/workflows/         # ci.yml
```

## Layering rules

1. **Core purity** — `packages/core` depends only on `pydantic` and `httpx`.
   No framework imports, no global I/O, no environment lookups. It can be
   open-sourced later without untangling anything (see the licensing ADR).
2. **Provider pattern** — every external data source implements a Protocol
   (`WeatherProvider` now; `AqiProvider` naming stays inside the aqi module
   for now; poetry/calendar/advice follow the same pattern). Sources can be
   swapped, combined or failed over without touching call-sites.
3. **Dual outputs** — every capability produces (a) typed Pydantic models
   for machines and (b) short Persian human text via `label_fa` /
   `user_message_fa`. MCP/API layers compose both.
4. **Errors** — `NasimError` subclasses carry a safe Persian
   `user_message_fa`; technical detail goes to logs only. Friendly error
   messages are a core feature, not an afterthought.
5. **Caching** — a `Cache` protocol with per-entry TTL; the default is a
   thread-safe in-memory implementation (weather 10 min, AQI 30 min). Redis
   and DB-backed caches implement the same protocol in Phase 2 so the
   serverless API can share behavior without code changes.
6. **Resilience** — one shared HTTP helper: timeouts, retries with
   exponential backoff on transient failures, no retry on 4xx. Graceful
   degradation: AQI failing must not take weather down; missing optional
   fields must not fail parsing.

## Data flow (v0.1.0)

```
caller (tests/CLI/MCP later)
  → CityRepository.search("مشهد")       # normalization + fuzzy match
  → OpenMeteoWeatherProvider.get_forecast(city.lat, city.lon, days)
      → Cache.get → miss → httpx (timeout, retries) → parse to models → Cache.set
  → typed WeatherForecast + Persian labels
```

## Testing strategy

- Unit tests over recorded fixtures and `httpx.MockTransport` — deterministic,
  offline, fast (no live services, ever).
- Live checks isolated behind the `integration` marker, excluded by default
  and never run in CI.
- Dataset integrity is itself tested (unique ids, coordinate bounds, all 31
  provinces, ≥150 cities, capitals present).

## What lands where (later milestones)

- `nasim.text_fa` (digits/ZWNJ/normalization) absorbs the cities normalize
  module; `cities` keeps importing it through a stable path.
- `nasim.poetry` ships `hafez.json` as package data next to an `ATTRIBUTION`
  file, exactly like `cities.json`.
- `nasim-mcp` will be its own distribution importing `nasim-core`; the MCP
  layer holds no business logic — tools are one-call adapters over core
  services.
