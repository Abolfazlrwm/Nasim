# NASIM · نسیم

A Persian city companion for web, Android, iOS and Windows, plus a separate
browser extension. The Python core also powers the HTTP API and MCP tools.
City listings and Hafez work offline in the companion; live conditions and AI
chat have separate service requirements.

<a href="./demo/companion/index.html" lang="fa" dir="rtl" class="md-button md-button--primary">نسیم را در مرورگر امتحان کن</a>

No install or sign-in. Try a verse search or bookmark two cities. After the first successful load, the city directory and divan work offline. Weather needs Open-Meteo; this static demo does not host an AI backend. To use chat, enter the HTTPS origin of a trusted Nasim API instead of the Pages address.

- **Evaluate the product:** [Presentation kit](showcase.md) and [installation guide](companion.md).
- **Try real model chat:** [Local AI quickstart](local-ai.md).
- **Integrate:** [HTTP API](api.md), [MCP](mcp.md), and [architecture](architecture.md).

## Run the workspace

Use Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --locked
uv run --locked uvicorn nasim_api.app:app --host 127.0.0.1 --port 8000
```

Open the companion at `http://127.0.0.1:8000/companion/index.html`.

## A sixty-second tour

```python
from nasim.cities import get_default_repository
from nasim.weather.open_meteo import OpenMeteoWeatherProvider
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.brief import build_daily_brief, format_daily_brief_fa
from nasim.poetry import PoetryRepository
from nasim.decision.compare import compare_cities, format_comparison_fa

city = get_default_repository().search("مشهد")[0]

weather = OpenMeteoWeatherProvider().get_forecast(city.lat, city.lon, days=3)
print(weather.current.temperature_c, weather.current.condition.label_fa)

air = OpenMeteoAirQualityProvider().get_air_quality(city.lat, city.lon)
print(air.aqi_us, air.category.label_fa)

brief = build_daily_brief(
    "تهران",
    cities=get_default_repository(),
    weather=OpenMeteoWeatherProvider(),
    air=OpenMeteoAirQualityProvider(),
    poetry=PoetryRepository.from_package_data(),
)
print(format_daily_brief_fa(brief))
```

## Where to go next

- [Cities](guide/cities.md) — fuzzy Persian search over 211 cities
- [Weather & Air Quality](guide/weather-aqi.md) — providers, caching, honesty labels
- [Decisions](guide/decisions.md) — should_i / what_to_wear / compare_cities
- [Calendar & Text](guide/calendar-text.md) — Jalali dates, Persian digits
- [Poetry](guide/poetry.md) — fal, search, poem of the day, weather→poem
- [Daily Brief](guide/brief.md) — the morning-card composition API
- [MCP Server](mcp.md) — use NASIM from Claude Desktop and friends
- [Privacy](privacy.md) and [Security](security.md)
