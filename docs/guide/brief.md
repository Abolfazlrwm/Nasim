# Daily Brief

The composition API that ties every Phase-1 capability into **one
deterministic Persian morning card** — the same data the MCP
`get_daily_brief` tool and the future PWA render. Data and rendering
are separate: build a `DailyBrief` model, then render it (or your own
UI) from it.

## Build and format

```python
from nasim.brief import build_daily_brief, format_daily_brief_fa
from nasim.cities import get_default_repository
from nasim.weather.open_meteo import OpenMeteoWeatherProvider
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.poetry import PoetryRepository

brief = build_daily_brief(
    "تهران",
    cities=get_default_repository(),
    weather=OpenMeteoWeatherProvider(),
    air=OpenMeteoAirQualityProvider(),
    poetry=PoetryRepository.from_package_data(),
)

print(format_daily_brief_fa(brief))
```

The rendered card contains: the Jalali date and weekday, current
conditions with feels-like temperature, the AQI reading **labelled as
a model estimate**, the group-aware advice with its disclaimer, a
`should_i` verdict with reasons, the ghazal of the day with its matla,
and the honesty closing line.

## Options

- `group` — sensitive group for the advice (`SensitiveGroup.RESPIRATORY`,
  ...), default `NONE`.
- `activities` — which decision verdicts to include; defaults to
  outdoor exercise.
- `day` — pin the date (defaults to today, Tehran time); also anchors
  the poem of the day, which makes briefs fully reproducible in tests.
- `province_fa` — disambiguate same-named cities.

## Determinism

Everything except the two live providers is deterministic: same city +
same day → same ghazal, same advice structure, same weekday. The
providers sit behind protocols (`WeatherProvider`,
`AirQualityProvider`), so tests and offline deployments inject fakes
— the core test suite runs entirely without network.
