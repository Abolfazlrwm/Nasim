# nasim-api

**The HTTP service and installable web app of
[NASIM (نسیم)](https://abolfazlrwm.github.io/Nasim/)** — Persian weather, air
quality, alerts, everyday decisions, Hafez readings and an optional AI chat
for Iran, served by FastAPI with production safeguards built in. Built on
[nasim-core](https://pypi.org/project/nasim-core/).

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-API%20guide-0f766e)](https://abolfazlrwm.github.io/Nasim/api/)
[![PyPI](https://img.shields.io/pypi/v/nasim-api)](https://pypi.org/project/nasim-api/)
[![Python versions](https://img.shields.io/pypi/pyversions/nasim-api)](https://pypi.org/project/nasim-api/)

## Highlights

- **Versioned `/v1` API**: fuzzy Persian city search and the 1,481-city
  national directory, weather with up to 16 forecast days, US-EPA air
  quality with advice for sensitive groups, configurable alerts, decisions
  (`should-i`, `what-to-wear`, `compare`), the daily brief and the full Hafez
  experience, including random intention draws with short readings.
- **Persian-first contract**: Persian OpenAPI descriptions, Persian values
  and structured Persian errors (`code`, `message_fa`, `hint_fa`,
  `request_id`). Model estimates are always labelled as estimates.
- **Ships its own front end**: the RTL progressive web app and the offline
  companion pages are inside the wheel; no build step.
- **Production safeguards**: per-client rate limiting scoped to the API,
  reverse-proxy aware client identification, request size limits, request
  IDs in every log line and error, security headers, GZip, JSON logs, and
  optional cross-worker counters on SQLite.
- **Optional extras**: an AI chat with a per-identity daily quota (Gemini,
  OpenRouter or a local Ollama) and, with `nasim-api[bot]`, a
  Telegram-compatible bot and Mini App.

## Install and run

```bash
pip install nasim-api            # or "nasim-api[bot]" for the messenger bot
nasim-api                        # http://127.0.0.1:8000, docs at /docs
```

The console script binds to `127.0.0.1:8000`. Set `NASIM_HOST=0.0.0.0` (and
`NASIM_PORT`) to listen on other interfaces, or run any ASGI server against
`nasim_api.app:app`:

```bash
uvicorn nasim_api.app:app --host 0.0.0.0 --port 8000 --workers 4
```

The repository's multi-stage Dockerfile builds the locked workspace into a
slim image:

```bash
git clone https://github.com/Abolfazlrwm/Nasim.git && cd Nasim
docker build -f packages/api/Dockerfile -t nasim-api .
docker run -p 8000:8000 nasim-api
```

## Embed the app

`build_app` takes typed settings, so tests and larger services can compose
the API without touching the environment:

```python
from nasim_api import build_app
from nasim_api.config import Settings

app = build_app(Settings(environment="prod", rate_limit_max=60, frontend_dir=""))
```

An empty `frontend_dir` runs headless: only the API, with the service card at
`/`.

## Configuration

Every setting is an environment variable with the `NASIM_` prefix (a local
`.env` file is read too).

| Variable | Purpose | Default |
| --- | --- | --- |
| `NASIM_HOST`, `NASIM_PORT` | Bind address of the `nasim-api` script | `127.0.0.1`, `8000` |
| `NASIM_ENVIRONMENT` | `dev` (readable request logs) or `prod` (one JSON log line per request) | `dev` |
| `NASIM_CORS_ORIGINS` | Comma-separated allowed origins | `*` |
| `NASIM_RATE_LIMIT_MAX`, `NASIM_RATE_LIMIT_WINDOW_S` | Requests per client per window on `/v1/*` (`0` disables) | `120`, `60` |
| `NASIM_TRUST_PROXY`, `NASIM_TRUSTED_PROXY_HOPS` | Read the client from `X-Forwarded-For` behind trusted proxies | `false`, `1` |
| `NASIM_MAX_REQUEST_BODY_BYTES` | Largest accepted request body (`0` disables) | `262144` |
| `NASIM_FRONTEND_DIR` | Directory of the web app; empty runs headless | bundled app |
| `NASIM_LOG_LEVEL` | Logging level | `INFO` |
| `NASIM_CHAT_PROVIDER`, `NASIM_CHAT_API_KEY`, `NASIM_CHAT_MODEL` | Chat model (`gemini`, `openrouter`, `ollama`); chat answers 503 without one | `gemini`, unset, provider default |
| `NASIM_CHAT_DAILY_QUOTA`, `NASIM_CHAT_DAILY_BUDGET` | Messages per identity per Tehran day, and per day overall | `10`, `200` |
| `NASIM_SHARED_STATE_DB` | SQLite file that shares rate-limit and quota counters across workers | unset (in-process) |
| `NASIM_WORKERS` | Declared worker count, shown on the operator dashboard | `1` |
| `NASIM_TG_BOT_TOKEN`, `NASIM_TG_WEBHOOK_SECRET` | Enable the bot webhook and Mini App (`[bot]` extra) | unset |
| `NASIM_TG_BOT_API_BASE` | Bot API base for Telegram-compatible messengers | `https://api.telegram.org` |
| `NASIM_ADMIN_TOKEN` | Enables `/internal/stats` and `/internal/dashboard` | unset (404) |

Security headers are sent in every environment. For a public deployment,
set `NASIM_ENVIRONMENT=prod` for structured logs, restrict
`NASIM_CORS_ORIGINS` to your own origins, and enable `NASIM_TRUST_PROXY` only
when the service is reachable exclusively through your proxies.

## Data and licensing

The code is MIT. The wheel also ships the Vazirmatn fonts (SIL OFL 1.1) and
an offline city catalog derived from GeoNames (CC BY 4.0) and the national
city directory (GPL-3.0), so the distribution declares
`MIT AND OFL-1.1 AND CC-BY-4.0 AND GPL-3.0-only`. Weather and air-quality
data come from [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).

## Links

- API guide: <https://abolfazlrwm.github.io/Nasim/api/>
- Multi-worker deployment: <https://abolfazlrwm.github.io/Nasim/deploy-workers/>
- Source and issues: <https://github.com/Abolfazlrwm/Nasim>
- Changelog: <https://github.com/Abolfazlrwm/Nasim/blob/main/CHANGELOG.md>
- Security policy: <https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md>
