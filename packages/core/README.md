# nasim-core

**Persian-first building blocks for apps and AI tools about Iran.** `nasim-core`
is the library behind [NASIM (نسیم)](https://abolfazlrwm.github.io/Nasim/): city
search over the national directory, live weather and air quality, an exact
Jalali calendar, Persian text helpers, and the complete divan of Hafez with
short, original readings.

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-abolfazlrwm.github.io%2FNasim-0f766e)](https://abolfazlrwm.github.io/Nasim/)
[![PyPI](https://img.shields.io/pypi/v/nasim-core)](https://pypi.org/project/nasim-core/)
[![Python versions](https://img.shields.io/pypi/pyversions/nasim-core)](https://pypi.org/project/nasim-core/)

## What is inside

| Area | Module | Highlights |
| --- | --- | --- |
| Cities | `nasim.cities` | 211 weather-ready cities in all 31 provinces; fuzzy search that folds Arabic ي/ك, diacritics, ZWNJ and Persian digits |
| National directory | `nasim.cities.directory` | 1,481 administrative cities (1404 snapshot); 1,008 carry a documented GeoNames point, the rest stay honestly unlocated instead of guessed |
| Weather | `nasim.weather` | Open-Meteo current conditions and up to 16 forecast days, TTL-cached, no API key |
| Air quality | `nasim.aqi` | US-EPA AQI with Persian advice for sensitive groups, always labelled as a model estimate |
| Decisions | `nasim.decision` | `should_i`, `what_to_wear`, `compare_cities` with Persian reasons |
| Calendar and text | `nasim.calendar_fa`, `nasim.text_fa` | Exact Gregorian ↔ Jalali conversion (jalaali algorithm), Persian digits and normalization |
| Poetry | `nasim.poetry` | 495 ghazals and 4,192 couplets; intention draws with short readings, search, poem of the day, weather-matched poems |
| Composition | `nasim.brief` | `build_daily_brief`: weather, air quality, advice and a poem in one Persian card |

Every model is a typed Pydantic v2 object, the package ships `py.typed`, and
the whole code base is checked with `mypy --strict`.

## Install

```bash
pip install nasim-core
# or
uv add nasim-core
```

Python 3.11 or newer. The IANA time-zone data comes with the package
(`tzdata`), so Tehran-local features work on Windows and slim containers too.

> **Import name.** The distribution is `nasim-core`; the import package is
> `nasim`. The unrelated `nasim` project on PyPI (a network attack simulator)
> uses the same import name, so do not install both into one environment.

## Quickstart (offline)

Everything below runs without network access; the datasets ship inside the
wheel.

```python
from datetime import date

from nasim.calendar_fa import gregorian_to_jalali
from nasim.cities import get_default_repository
from nasim.cities.directory import search_directory
from nasim.poetry import PoetryRepository
from nasim.poetry.verse_draw import draw_verse
from nasim.text_fa import to_persian_digits

# Fuzzy, normalised Persian search: the Arabic spelling still finds Tehran.
tehran = get_default_repository().search("طهران")[0]
print(tehran.name_fa, tehran.province_fa, tehran.lat, tehran.lon)

# The national directory is honest about cities without a documented point.
fars = search_directory("", province="فارس")
unlocated = [city.name_fa for city in fars if city.lat is None]
print(len(fars), "cities in Fars,", len(unlocated), "without coordinates")

# Exact Jalali conversion: Nowruz 1404.
nowruz = gregorian_to_jalali(date(2025, 3, 21))
print(nowruz.year, nowruz.month, nowruz.day, to_persian_digits(str(nowruz.year)))

# An intention draw: a random couplet with a short, original reading.
card = draw_verse(PoetryRepository.from_package_data())
print(" / ".join(card.lines))
print(card.theme_fa, "—", card.interpretation_fa)
```

## Live weather and air quality

Providers are plain classes you construct and inject; nothing is a hidden
global. They call [Open-Meteo](https://open-meteo.com/) over HTTPS and cache
responses in memory.

```python
from nasim.aqi import get_advice
from nasim.aqi.open_meteo import OpenMeteoAirQualityProvider
from nasim.cities import get_default_repository
from nasim.decision import Activity, should_i
from nasim.weather.open_meteo import OpenMeteoWeatherProvider

isfahan = get_default_repository().search("اصفهان")[0]
weather = OpenMeteoWeatherProvider()
air = OpenMeteoAirQualityProvider()
try:
    forecast = weather.get_forecast(isfahan.lat, isfahan.lon, days=3)
    print(forecast.current.temperature_c, forecast.current.condition)
    print(should_i(forecast, Activity.OUTDOOR_EXERCISE).verdict)

    quality = air.get_air_quality(isfahan.lat, isfahan.lon)
    advice = get_advice(quality.category)
    print(quality.aqi_us, advice.title_fa, advice.disclaimer_fa)
finally:
    weather.close()
    air.close()
```

Upstream failures raise `nasim.errors.ProviderError`; a non-JSON or
malformed body raises its subclass `ProviderDataError`, and a forecast day
with missing fields is dropped instead of failing the whole forecast. Every
NASIM error carries a safe Persian `user_message_fa` for end users.

## Data and licensing

The source code is [MIT](https://github.com/Abolfazlrwm/Nasim/blob/main/LICENSE).
The wheel also bundles data with its own terms, so the distribution declares
the SPDX expression `MIT AND CC-BY-4.0 AND GPL-3.0-only`:

- City coordinates and populations: [GeoNames](https://www.geonames.org/), CC BY 4.0.
- National city directory: [sajaddp/list-of-cities-in-Iran](https://github.com/sajaddp/list-of-cities-in-Iran), GPL-3.0.
- Hafez: the poems are in the public domain; the transcription chain is credited in `ATTRIBUTION.md`.
- Weather and air-quality data fetched at runtime: Open-Meteo, CC BY 4.0 (attribution required).

Full attributions ship in the wheel's license files and in
[NOTICE.md](https://github.com/Abolfazlrwm/Nasim/blob/main/NOTICE.md).

## Links

- Documentation: <https://abolfazlrwm.github.io/Nasim/>
- Source and issues: <https://github.com/Abolfazlrwm/Nasim>
- Changelog: <https://github.com/Abolfazlrwm/Nasim/blob/main/CHANGELOG.md>
- Security policy: <https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md>
- Related packages: [nasim-api](https://pypi.org/project/nasim-api/),
  [nasim-mcp](https://pypi.org/project/nasim-mcp/),
  [nasim-client](https://pypi.org/project/nasim-client/),
  [nasim-tgbot](https://pypi.org/project/nasim-tgbot/)
