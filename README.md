# NASIM (نسیم)

**Current product:** 1,481 Iranian administrative cities (1404 snapshot; 1,008 documented weather points), intention-first draws from 4,192 Hafez couplets with short readings, and opt-in AI chat via a configured NASIM server (Gemini, OpenRouter or local Ollama).

[Cross-platform companion: features, installation and build](docs/companion.md)

**Persian weather, air quality & Hafez — for people and AI.**

NASIM is a Persian-first daily companion for people in Iran: weather, air
quality (AQI), practical advice, plus Hafez fal (فال حافظ) and Persian poetry
matched to the weather and mood. One core, several doors:

1. a Python core library,
2. an **MCP server** usable from any MCP client (Claude Desktop, Cursor,
   Cline, Continue, Gemini CLI, local models) — shipped in v0.4.0,
3. a multi-user website (PWA) — Phase 2,
4. later Windows/mobile wrappers around the PWA.

> Status: **v1.10.0 — «همه‌جا» part 2: a Manifest-V3 browser
> extension (wttr.in by default, or your own deployment — the only
> host permissions it will ever ask for), and the PWA learns user
> customization: system/dark/light theme plus °C/°F display units
> (display-only; the API always speaks Celsius)** — on top of v1.4.0's streaming chat (SSE
> + quota peek + the dependency-free JS client), v1.3.0's free-tier LLM
> chat, multi-city push digests (v1.2.0), web push without a NASIM-side
> sender (v1.1.0), accounts & sync without an account server (v1.0.0),
> the hardened FastAPI service (17 GET endpoints + two chat POSTs, MCP
> 18 tools), docs site and release automation. Roadmap:
> [CHANGELOG.md](CHANGELOG.md). License: **MIT (fully open source)** —
> see [LICENSE](LICENSE).

## What's inside (v0.5.0)

- **`nasim.cities`** — 211 Iranian cities (all 31 provinces) with Persian +
  English names, coordinates, populations (GeoNames, CC BY 4.0) and a fuzzy
  Persian search that survives Arabic/Persian letter variants (ي/ی، ك/ک),
  ZWNJ, Persian digits and small typos.
- **`nasim.weather`** — `WeatherProvider` protocol + `OpenMeteoWeatherProvider`
  (free, no API key): current conditions and up to 16 forecast days, WMO
  weather codes mapped to Persian labels, TTL caching, retries with backoff.
- **`nasim.aqi`** — US-EPA AQI categories with Persian names, EPA palette
  colors, dominant-pollutant detection via per-pollutant sub-indices, and the
  Open-Meteo air-quality provider. Every output is honestly labeled as a
  **model estimate**, not a ground-station reading. `get_advice()` adds
  group-specific guidance (children, elderly, respiratory and heart
  patients) — always with the not-medical-advice disclaimer.
- **`nasim.decision`** — `should_i(forecast, activity)` for everyday
  activities (ورزش بیرون، پیک‌نیک، خشک کردن لباس، باز کردن پنجره، شستن ماشین)
  with a three-level verdict (بله / با احتیاط / نه) and transparent Persian
  reasons; `what_to_wear()` clothing suggestions.
- **`nasim.poetry`** — Hafez, out of the box: the bundled **495 ghazals /
  4,192 couplets** (public-domain texts, credited transcription chain in
  ADR 0007), couplet-level Persian search that forgives orthography
  variants, **deterministic fal** (one ghazal per Jalali day, optional
  personal seed, NASIM-original interpretations + honest disclaimer),
  poem-of-the-day, and a ghazal matched to the current weather with the
  reason attached. Bring your own divan via a documented schema
  ([docs/poetry-dataset.md](docs/poetry-dataset.md)).
- **`nasim.calendar_fa`** — exact Jalali calendar with **zero dependencies**:
  Gregorian ↔ Jalali conversion (jalaali algorithm, verified against known
  Nowruz dates and cross-checked day-by-day), Persian month/weekday names,
  «۱۲ آذر ۱۴۰۵» formatting, leap years.
- **`nasim.text_fa`** — Persian/Arabic-Indic digit conversion, `normalize_fa`
  (single home for Persian text folding) and small formatters for
  temperatures and wind in Persian.
- **`nasim.cache`** — `Cache` protocol with a thread-safe in-memory TTL
  implementation (Redis/DB backends arrive with Phase 2).
- **`nasim.errors`** — typed error hierarchy where every error carries a safe
  Persian `user_message_fa` for end users.
- **`nasim.brief` / `compare_cities`** — composition APIs: the deterministic
  Persian morning card (`build_daily_brief` + `format_daily_brief_fa`) and the
  two-city comparison with a transparent verdict.
- **`nasim-api`** (`packages/api`) — the FastAPI HTTP service: **17 read-only
  endpoints** over cities, weather, air quality, **alerts**, decisions, poetry and the
  daily brief; Persian labels on the JSON wire (`{"value", "label_fa"}`),
  Persian error bodies (incl. per-field 422 translations), rate limiting,
  request-ID logging, defensive headers, OpenAPI at `/docs`, a Dockerfile —
  **and the Persian PWA served at `/`**: offline-first, RTL, light/dark,
  seven views, build-free vanilla frontend, preferences in localStorage
  only.
- **`nasim-mcp`** (`packages/mcp`) — the MCP server on the official `mcp` SDK
  (2.x, MIT): **17 tools**, **2 prompts** and **4 resources** over stdio, with
  Persian descriptions and Persian-keyed outputs (see below).
- **`extension/`** — the Manifest-V3 browser extension (v1.10.0): a
  Persian weather popup, wttr.in by default or your own NASIM
  deployment; see [extension/README.md](extension/README.md).
- **`nasim-tgbot`** (`packages/tgbot`) — the messenger bot + Telegram
  Mini App (v1.9.0): `/weather`, `/brief`, `/cities`, `/about` over any
  Telegram-compatible Bot API (base URL via env — no invented endpoints),
  double-locked webhook, official `initData` HMAC verification. See
  [docs/everywhere.md](docs/everywhere.md).

## Quickstart

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Abolfazlrwm/Nasim.git
cd nasim
uv sync                # one-command setup (workspace + dev tools)
uv run pytest          # one-command test
```

## Use it from any MCP client

Add NASIM to Claude Desktop / Cursor / Cline (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "nasim": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/Nasim", "run", "nasim-mcp"]
    }
  }
}
```

Then ask in Persian: «فال امروز من چیه؟» / «الان تو رشت ورزش بکنم؟» /
«تهران و شیراز کدوم برای پیک‌نیک بهتره؟» — the server exposes 17 tools:
`search_cities`, `get_city`, `get_weather`, `get_air_quality`,
`get_air_advice`, `should_i`, `what_to_wear`, `compare_cities`,
`fal_hafez`, `search_poems`, `poem_of_the_day`, `weather_poem`,
`get_poem`, `to_jalali`, `to_gregorian` and `get_daily_brief`, plus the
`daily_brief` and `fal_reading` prompts and the
`nasim://poetry/ghazal/{number}` resource.
Details and the remote-uvx config: [packages/mcp/README.md](packages/mcp/README.md).

A first look at the library:

```python
from nasim.cities import get_default_repository
from nasim.weather.open_meteo import OpenMeteoWeatherProvider
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider

repo = get_default_repository()
city = repo.search("مشهد")[0]

weather = OpenMeteoWeatherProvider().get_forecast(city.lat, city.lon, days=3)
print(weather.current.temperature_c, weather.current.condition.label_fa)

air = OpenMeteoAirQualityProvider().get_air_quality(city.lat, city.lon)
print(air.aqi_us, air.category.label_fa, air.dominant_pollutant)
```

## Quality gates

| Gate | Command | Status |
| --- | --- | --- |
| Lint + format | `uv run ruff check .` / `uv run ruff format --check .` | clean |
| Types | `uv run mypy` (strict) | clean |
| Tests | `uv run pytest --cov=nasim --cov=nasim_mcp --cov=nasim_api --cov=nasim_client --cov=nasim_tgbot --cov-fail-under=85` · `deno test tests/deno/ -A` · `node scripts/test_sync_client.mjs` · `node scripts/test_voice.mjs` · `node scripts/test_digest_ui.mjs` · `node scripts/test_client_js.mjs` · `node scripts/test_prefs_js.mjs` · `node scripts/test_extension.mjs` · `python3 scripts/smoke_deploy.py <url> --admin-token …` (against a deployment) · `node scripts/test_push_decision.mjs` · `node scripts/test_push_sender.mjs` | 529 pytest (core 310 · API 134 · MCP 46 · client 16 · tgbot 23) + 20 Deno (13 digest + 7 push) + 82 node tests (13 sync · 20 push-decision · 6 push-sender · 9 voice · 8 digest-UI · 8 client-js · 7 prefs · 11 extension) |
| Dependency audit | `uv run pip-audit --skip-editable` | blocking in CI |

Tests never call live services. Recorded fixtures plus `httpx.MockTransport`
cover all provider behavior; live Open-Meteo checks exist but are opt-in:

```bash
uv run pytest -m integration   # hits the real API; not run in CI
```

CI runs on every push/PR (ruff, mypy, pytest with coverage, pip-audit).

## Documentation

- [README.fa.md](README.fa.md) — راهنمای فارسی
- [docs/data-sources.md](docs/data-sources.md) — verified endpoints, variables,
  free-tier terms and licenses for Open-Meteo and GeoNames
- [docs/architecture.md](docs/architecture.md) — monorepo layout and layering
- [docs/decisions/](docs/decisions/) — short ADRs (uv workspace, Open-Meteo
  as primary provider, US AQI scale, city data provenance, licensing plan)
- [NOTICE.md](NOTICE.md) — data & library attributions
- [PRIVACY.md](PRIVACY.md) — what NASIM stores (almost nothing) and why
- [SECURITY.md](SECURITY.md) — reporting a vulnerability

## Roadmap

| Milestone | Scope |
| --- | --- |
| v0.1.0 ✅ | scaffold + CI + cities + weather & AQI (Open-Meteo) |
| v0.2.0 ✅ | fully open source (MIT) · `text_fa`, `calendar_fa` (Jalali), AQI advice, decision engine (`should_i`, `what_to_wear`) |
| v0.3.0 ✅ | poetry: Hafez dataset (495 ghazals), fal, search, poem-of-the-day, weather→poem |
| v0.4.0 ✅ | MCP server: 14 tools + 2 prompts + resources over stdio for every MCP client |
| v0.5.0 ✅ | `daily_brief`, `compare_cities`, docs site (MkDocs Material), release automation (Phase 1 complete) |
| v0.6.0 ✅ | FastAPI service: 16 read-only endpoints, Persian labels on the wire, Dockerfile (Phase 2 begins) |
| v0.7.0 ✅ | Persian PWA (offline-first, localStorage-only prefs) + production hardening (Phase 2 complete) |
| v0.8.0 ✅ | Alerts: threshold engine + `/v1/alerts` + `get_alerts` + PWA banners/client notifications (Phase 3 begins) |
| v0.9.0 ✅ | PWA v2: SVG forecast chart, custom alert thresholds, Persian 502 for upstream failures |
| v1.0.0 ✅ | Accounts & cloud sync (user-owned Supabase, RLS, no SDK); data export |
| v1.1.0 ✅ | Real web push via the user's own Edge Function (pg_cron, VAPID, no deps) |
| v1.2.0 ✅ | Multi-city digest subscriptions (one row per device+city); push glue executed under `deno test`; `nasim-client` 0.1.0 (dependency-free, contract-tested) |
| v1.3.0 ✅ | Chat with NASIM: free-tier LLM providers, 10 msgs/day server quota, real weather context, no storage; `chat_with_nasim` (MCP) + `client.chat()` + PWA view |
| v1.4.0 ✅ | Streaming chat over SSE with an honest `error` event; `GET /v1/chat/quota` peek; `packages/client-js` (dependency-free, socket-tested in CI); PWA delta rendering with plain-POST fallback |
| v1.5.0 ✅ | Weekly digest email from the user's own Supabase project (`nasim-digest` + Resend, Persian weekday scheduling); `/internal/stats` + `/internal/dashboard` behind `NASIM_ADMIN_TOKEN` with masked identities; PWA voice input via the Web Speech API (fa-IR) |
| v1.6.0 ✅ | `NASIM_SHARED_STATE_DB`: one SQLite file so uvicorn workers share the rate limit and the daily quota (BEGIN IMMEDIATE atomic spend, wall clock, single-host honesty); settings-card digest subscription UI (`digest.js` + sync.js REST glue, ≤4 cities, honest PGRST205/RLS error mapping) |
| v1.7.0 ✅ | Worker visibility (ADR 0021): `process.pid` in `/internal/stats`, `NASIM_WORKERS` declared count + fail-fast validation, live-worker heartbeat in the shared file (60 s window, piggybacked into the hit transaction), honest Persian advisory when declared>1 while in-process; `docs/deploy-workers.md` with systemd/Docker examples |
| v1.8.0 ✅ | Audit release: fixed the stale `nasim_api._version` the dashboard mis-reported (consistency tests now pin pyproject ⇄ module ⇄ /about), completed the SW precache (`OFL.txt`, cache v6, completeness test), documented `NASIM_RATE_LIMIT_WINDOW_S`, corrected the node-test counts; `scripts/smoke_deploy.py` — the deploy checklist as one command (exit 0/1/2, advisory = warning), tested against a real uvicorn server |
| v1.9.0 ✅ | «همه‌جا» part 1: `nasim-tgbot` — messenger bot (`/weather`, `/brief`, `/cities`, `/about`) over any Telegram-compatible Bot API (`NASIM_TG_BOT_API_BASE`; no invented endpoints), webhook double-locked (secret path + header, constant-time), Telegram Mini App at `/bot/miniapp` with official initData HMAC verification (24 h freshness), operator CLI `set-webhook`; unconfigured = structured 404. Untrusted identity is never trusted |
| v1.10.0 ✅ | «همه‌جا» part 2: `extension/` MV3 popup (default wttr.in, optional own-deployment origin via `optional_host_permissions` — the only host ask; city/unit in chrome.storage.sync; WMO labels = honest copy of core's table) + PWA «نمایش و واحدها» settings card (theme system/dark/light with OS-following, °C/°F display units incl. compare-delta; thresholds stay °C by design) + `prefs.js` pure helpers, node-tested; a 24/12-clock toggle was deliberately NOT built — no real surface exists for it |
| v1.11.0+ | Feedback-driven only — nothing speculative on the map |

## License

MIT — free to use, modify and distribute, including commercially. See
[LICENSE](LICENSE). The licensing history and decision:
[docs/decisions/0006-full-open-source-mit.md](docs/decisions/0006-full-open-source-mit.md).
Bundled third-party data keeps its own licenses and attribution
([NOTICE.md](NOTICE.md)).

Maintainer: Abolfazl Ranjbaran — abolfazlranjbaran.dev@gmail.com ·
Telegram [@Abolfazl_rwm](https://t.me/Abolfazl_rwm)
