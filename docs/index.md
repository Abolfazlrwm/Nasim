# NASIM (نسیم)

**Persian weather, air quality & Hafez — for people and AI.**

NASIM is a Persian-first daily companion for people in Iran: weather,
air quality, practical decisions, plus Hafez fal (فال حافظ) and poetry
matched to the weather. One core, several doors:

1. a Python core library (`nasim-core`),
2. an MCP server (`nasim-mcp`) usable from Claude Desktop, Cursor,
   Cline, Continue, Gemini CLI and local models,
3. a multi-user website (PWA) — Phase 2,
4. later Windows/mobile wrappers around the PWA.

Everything user-facing is Persian. Every output carries honest labels —
model estimates, not ground-station readings — and disclaimers. NASIM
is MIT-licensed and fully open source.

## Quickstart

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Abolfazlrwm/Nasim.git
cd nasim
uv sync            # one-command setup (workspace + dev tools)
uv run pytest      # 274 offline tests, no network needed
```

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
