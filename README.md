# NASIM · نسیم

[فارسی](README.fa.md) · [Documentation](https://abolfazlrwm.github.io/Nasim/) · [Preview kit](docs/showcase.md) · [Changelog](CHANGELOG.md)

**A Persian daily companion for Iranian cities.** Find your city, check the weather and air quality, or draw a Hafez couplet after setting an intention. The national directory and poetry work offline in the companion. Fresh forecasts and AI responses need a configured service; a missing reading is never replaced with a neighboring city's value.

## Start here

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

## Contribute and operate

[Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md) · [Worker deployment](docs/deploy-workers.md) · [Privacy](PRIVACY.md) · [Security reporting](SECURITY.md)

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

Python tests exclude the opt-in live Open-Meteo checks by default. CI also verifies JavaScript and Deno contracts and starts the production container. For native builds and offline browser tests see the [companion guide](docs/companion.md).

**Licensing:** the code is [MIT](LICENSE). Bundled datasets and fonts have their own terms, including GPL-3.0 for the administrative directory and CC BY 4.0 for GeoNames points. See [notices and attribution](NOTICE.md). Historical release milestones are in the [changelog](CHANGELOG.md); `main` can contain unreleased changes.

Maintainer: Abolfazl Ranjbaran — abolfazlranjbaran.dev@gmail.com · [Telegram](https://t.me/Abolfazl_rwm)
