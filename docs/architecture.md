# Architecture

NASIM serves the same Persian city, weather, air-quality and Hafez domain
through several interfaces. The Python workspace is the source of truth for
that domain. The optional notification functions run in a user's own Supabase
project; the public API does not store accounts or send email on their behalf.

| Component | Responsibility | Boundary |
| --- | --- | --- |
| `nasim-core` | Bundled GeoNames cities and Hafez poems, Persian dates and text, weather/AQI providers, decisions, briefs, alerts and chat quota | No dependency on FastAPI or MCP; Open-Meteo I/O is behind provider interfaces |
| `nasim-api` | FastAPI route registration, configuration, validation, operator dashboard and PWA | `nasim-api` CLI or `uvicorn nasim_api.app:app`; ships its static UI in the wheel |
| `nasim-mcp` | MCP tools, prompts and resources over stdio | `nasim-mcp` CLI; protocol tests run a real child process |
| `nasim-client` / `client-js` | Typed Python and dependency-free JavaScript HTTP clients | Consumers of the public API, not another implementation of the domain |
| `nasim-tgbot` | Optional messenger webhook, Bot API adapter and Telegram Mini App | Mounted by the API when installed; disabled integrations do not impersonate working bots |
| `extension` | Manifest V3 weather popup and options | Separate browser client; not bundled into the API wheel |
| `nasim-push` / `nasim-digest` | Scheduled notifications, verified-account test sends, weather fetch and delivery | Deno functions inside the configured Supabase project; service-role credentials stay there |

## Request and state boundaries

- **Forecast:** the API or MCP resolves a city, calls the weather and AQI providers,
  then formats core models. Provider TTL caches are process-local; forecasts are
  model estimates, not ground-station measurements.
- **Accounts:** the PWA is usable without an account. Optional sync goes directly
  to the user's Supabase project. Row-level security restricts user writes;
  service-role reads in notification jobs must explicitly scope user operations.
- **Offline:** an installed shell and selected public API responses can be served
  from the device. A network fallback is marked stale. Bot, chat quota and operator
  routes are not offline data sources.
- **Quotas:** in-memory defaults are per process. Optional SQLite counters use
  transactions on one host; a shared SQLite path is not a multi-host quota service.
  See [worker deployment](deploy-workers.md) before increasing worker count.
- **Notifications:** push groups rows by owner and endpoint; a digest resolves its
  recipient from confirmed Auth data. The two functions call Open-Meteo directly,
  so notification delivery is independent of availability of the public NASIM API.

## Checks before deployment

Use the locked Python workspace (Python 3.11 or newer; CI tests 3.11 through 3.14).
CI checks Ruff, mypy's configured package set, pytest with an 85% coverage floor,
Deno notification tests, JavaScript contracts and the locked runtime dependencies.
The image job starts the production container and checks health, a bundled city,
a static asset and package imports. These checks do not create Supabase tables,
register a bot, send real messages or establish production capacity.

- [HTTP API](api.md) · [MCP](mcp.md) · [PWA](pwa.md) · [messenger and extension](everywhere.md)
- [Account setup](supabase-setup.md) · [push setup](push-setup.md) · [digest setup](digest-setup.md)
