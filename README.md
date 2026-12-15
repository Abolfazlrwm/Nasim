# NASIM · نسیم

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Abolfazlrwm/Nasim/actions/workflows/codeql.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/codeql.yml)
[![Docs](https://github.com/Abolfazlrwm/Nasim/actions/workflows/docs.yml/badge.svg)](https://abolfazlrwm.github.io/Nasim/)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Abolfazlrwm/Nasim/badge)](https://scorecard.dev/viewer/?uri=github.com/Abolfazlrwm/Nasim)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/17733/badge)](https://www.bestpractices.dev/projects/17733)
[![Release](https://img.shields.io/github/v/release/Abolfazlrwm/Nasim)](https://github.com/Abolfazlrwm/Nasim/releases/latest)
[![PyPI](https://img.shields.io/pypi/v/nasim-core?label=PyPI%20nasim-core)](https://pypi.org/project/nasim-core/)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-3776ab)](CONTRIBUTING.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-0f766e)](LICENSE)

[Try Nasim in your browser](https://abolfazlrwm.github.io/Nasim/demo/companion/index.html) · [فارسی](README.fa.md) · [Documentation](https://abolfazlrwm.github.io/Nasim/) · [Preview kit](docs/showcase.md) · [Changelog](CHANGELOG.md)

**A Persian daily companion for Iranian cities.** Find your city, check the weather and air quality, or draw a Hafez couplet after setting an intention. The national directory and poetry work offline in the companion. Fresh forecasts and AI responses need a configured service; a missing reading is never replaced with a neighboring city's value.

## Start here

**Directory vs forecast coverage.** All 1,481 listed cities are searchable;
1,008 have documented coordinates. For the other 473, you can find and bookmark
the city, but its name alone cannot supply a forecast. Weather and AQI are
[model estimates](docs/data-sources.md), not readings from a local station.

| I want to… | Where to go |
| --- | --- |
| Try or present the product | [Preview 02 review kit](docs/showcase.md): offline demo, four-slide Persian PDF and six downloads. [Successful kit builds on GitHub](https://github.com/Abolfazlrwm/Nasim/actions/workflows/showcase.yml). |
| Use it on my device | [Web, Android, iOS, Windows and browser extension](docs/companion.md). These are evaluation builds, not store releases. The iOS device app needs an Apple team signature. |
| Run real AI without a cloud key | [Local Ollama demonstration](docs/local-ai.md). The first run downloads model weights. Gemini and OpenRouter are optional server-side alternatives. |
| Build an integration | [HTTP API](docs/api.md), [Python client](packages/client/README.md), [JavaScript client](packages/client-js/README.md), or [MCP tools and resources](docs/mcp.md). |

## What's available

- **Cities:** 1,481 administrative cities across all 31 provinces in the **1404** snapshot. There are documented coordinates for 1,008; the remaining 473 are still searchable and can be bookmarked. Use the directory's `admin_id` to distinguish namesakes. The older 211-city forecast catalog remains available for existing integrations.
- **Weather and US AQI:** Open-Meteo model estimates, not ground-station measurements. See [data sources](docs/data-sources.md) and the provider's terms before commercial use.
- **Hafez:** 495 offline ghazals and 4,192 couplets. A random draw includes the ghazal, verse number and a short original thematic reading. The seeded daily fal is a separate, repeatable feature.
- **Chat:** optional Persian conversations with real model provenance and daily budgets. A selected city can supply weather context; no coordinates means no invented conditions. The `echo` provider is for tests, not an AI model.

## Run from source

Use Python **3.11+** for the whole workspace and [uv](https://docs.astral.sh/uv/):

```sh
git clone https://github.com/Abolfazlrwm/Nasim.git
cd Nasim
uv sync --locked
uv run --locked uvicorn nasim_api.app:app --host 127.0.0.1 --port 8000
```

Open [the companion](http://127.0.0.1:8000/companion/index.html) or [interactive API docs](http://127.0.0.1:8000/docs). The full web app is at the site root. No model credentials are needed to browse cities or poetry.

```python
from nasim_client import NasimClient

nasim = NasimClient("http://127.0.0.1:8000")
page = nasim.search_directory("شیراز", province="فارس", has_coordinates=True)
city = nasim.directory_city(page["cities"][0]["admin_id"])
card = nasim.draw_verse()
print(city["name_fa"], card["lines"], card["interpretation_fa"])
```

## Python packages

| Package | What it is | Install | PyPI |
| --- | --- | --- | --- |
| [`nasim-core`](packages/core/README.md) | The library: cities and the national directory, weather and AQI providers, Jalali calendar, Hafez | `pip install nasim-core` | [![PyPI](https://img.shields.io/pypi/v/nasim-core?label=)](https://pypi.org/project/nasim-core/) |
| [`nasim-api`](packages/api/README.md) | FastAPI service with the web app, chat and operator dashboard | `pip install "nasim-api[bot]"` | [![PyPI](https://img.shields.io/pypi/v/nasim-api?label=)](https://pypi.org/project/nasim-api/) |
| [`nasim-mcp`](packages/mcp/README.md) | Model Context Protocol server with 18 tools for AI assistants | `uvx nasim-mcp` | [![PyPI](https://img.shields.io/pypi/v/nasim-mcp?label=)](https://pypi.org/project/nasim-mcp/) |
| [`nasim-client`](packages/client/README.md) | Typed, dependency-free Python client for the API | `pip install nasim-client` | [![PyPI](https://img.shields.io/pypi/v/nasim-client?label=)](https://pypi.org/project/nasim-client/) |
| [`nasim-tgbot`](packages/tgbot/README.md) | Telegram-compatible bot and Mini App, mounted by the API | `pip install "nasim-api[bot]"` | [![PyPI](https://img.shields.io/pypi/v/nasim-tgbot?label=)](https://pypi.org/project/nasim-tgbot/) |

All five packages are published on PyPI through trusted publishing: every release is built once in CI, installed into a clean environment on Linux and Windows before publishing, and ships with SLSA build provenance, PyPI attestations and an SBOM; see [Releasing](docs/releasing.md).

## Engineering

```mermaid
flowchart LR
    core["nasim-core<br/>domain + bundled data"]
    api["nasim-api<br/>FastAPI + web app"]
    mcp["nasim-mcp<br/>MCP over stdio"]
    bot["nasim-tgbot<br/>bot + Mini App"]
    clients["nasim-client · client-js<br/>companion apps · extension"]
    meteo[("Open-Meteo")]
    llm[("Gemini · OpenRouter · Ollama")]
    core --> api & mcp & bot
    bot -. "[bot] extra" .-> api
    clients -- "HTTP /v1" --> api
    core -- "weather, AQI" --> meteo
    core -- "optional chat" --> llm
```

- **One domain, many surfaces:** the core has no web or MCP dependency; the API, MCP server and bot are thin adapters, and the Python client is contract-tested against the live OpenAPI schema.
- **Quality gates on every pull request:** Ruff, strict mypy, pytest with a line-and-branch coverage floor of 85% (currently above 90%) on Python 3.11 to 3.14 and Windows, Deno and JavaScript contract tests, a real-browser chat test, the production container, CodeQL and a hash-pinned dependency audit. Every GitHub Action is pinned to a commit SHA, Dependabot keeps actions, Python and npm tooling current, OpenSSF Scorecard grades the supply chain weekly, and the project is enrolled in the OpenSSF Best Practices badge programme.
- **Honest by design:** model estimates are labelled, unlocated cities never borrow a neighbor's weather, and disabled features answer with structured Persian errors instead of pretending. Decisions are recorded as [ADRs](docs/decisions/).

## Contribute and operate

[Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Governance](GOVERNANCE.md) · [Roadmap](ROADMAP.md) · [Worker deployment](docs/deploy-workers.md) · [Privacy](PRIVACY.md) · [Security reporting](SECURITY.md) · [Security assurance case](docs/security-assurance.md)

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

Python tests exclude the opt-in live Open-Meteo checks by default. CI also verifies JavaScript and Deno contracts and starts the production container. For native builds and offline browser tests see the [companion guide](docs/companion.md).

**Licensing:** the code is [MIT](LICENSE). Bundled datasets and fonts have their own terms, including GPL-3.0 for the administrative directory and CC BY 4.0 for GeoNames points. See [notices and attribution](NOTICE.md). Historical release milestones are in the [changelog](CHANGELOG.md); `main` can contain unreleased changes.

Maintainer: Abolfazl Ranjbaran — abolfazlranjbaran.dev@gmail.com · [Telegram](https://t.me/Abolfazl_rwm)
