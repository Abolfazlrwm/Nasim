# nasim-client

**A typed, dependency-free Python client for the
[NASIM (نسیم) HTTP API](https://abolfazlrwm.github.io/Nasim/api/)** — the
same `/v1` surface the NASIM web app and companion apps use. Standard
library only, written against the API's OpenAPI contract and tested against
the real FastAPI application on every commit.

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-API%20guide-0f766e)](https://abolfazlrwm.github.io/Nasim/api/)
[![PyPI](https://img.shields.io/pypi/v/nasim-client)](https://pypi.org/project/nasim-client/)
[![Python versions](https://img.shields.io/pypi/pyversions/nasim-client)](https://pypi.org/project/nasim-client/)

## Install

```bash
pip install nasim-client
```

Python 3.11 or newer, no third-party dependencies. You need a running NASIM
API — your own deployment (`pip install nasim-api && nasim-api`) or any host
you trust.

## Quickstart

```python
from nasim_client import NasimApiError, NasimClient

nasim = NasimClient("https://your-nasim-host")

# The national directory: 1,481 cities, paged, honest about missing points.
page = nasim.search_directory("", province="فارس", has_coordinates=True, limit=5)
city = nasim.directory_city(page["cities"][0]["admin_id"])
print(city["name_fa"], city["county_fa"], page["next_offset"])

# An intention draw from the Hafez dataset; `previous` avoids a repeat.
first = nasim.draw_verse()
card = nasim.draw_verse(previous=first["card_id"])
print(" / ".join(card["lines"]), "—", card["interpretation_fa"])

# Errors carry the API's Persian message and the request id from the logs.
try:
    nasim.weather("شهری-که-نیست")
except NasimApiError as error:
    print(error.status, error.code)  # 404 city_not_found
    print(error.message_fa, error.request_id)
```

Persian city names are URL-quoted for you. `next_offset` is `None` on the
last page; use `has_coordinates=False` to list the cities without a
documented point, and pass `admin_id` (not the bookmark `id`) to directory
lookups and chat context.

## Live data

These calls reach Open-Meteo through the server, so they need a deployment
with outbound network access:

```python
from nasim_client import NasimClient

nasim = NasimClient("https://your-nasim-host")

nasim.weather("تهران", days=3)  # current conditions and forecast
nasim.air_quality("اهواز")  # US AQI, pollutants, honesty labels
nasim.alerts("شیراز", heat_c=42)  # alerts with your own warning tiers
nasim.daily_brief("قم")  # the composed morning card
nasim.compare("تهران", "اصفهان")  # two cities side by side

# Chat needs a model configured on the server; streaming yields SSE events.
for event in nasim.chat_stream("فردا کوه‌پیمایی خوبه؟", city="تهران"):
    print(event)
```

## Every method

| Area | Methods |
| --- | --- |
| Meta | `about`, `healthz`, `openapi` |
| Cities | `search_cities`, `city`, `search_directory`, `directory_city` |
| Conditions | `weather`, `air_quality`, `air_advice`, `alerts` |
| Decisions | `should_i`, `what_to_wear`, `compare`, `daily_brief` |
| Poetry | `draw_verse`, `fal`, `poetry_search`, `poem_of_the_day`, `ghazal`, `weather_poem` |
| Chat | `chat`, `chat_stream` |

## Transport and contract

The transport is pluggable: `NasimClient(transport=...)` accepts any callable
with the documented signature, which is how the test suite drives the real
API application in-process without a socket. The default transport is
`urllib` with a 15-second timeout.

The contract tests assert that every client method targets a live OpenAPI
operation of the current API, so a renamed route fails CI before it can fail
a caller.

## Links

- API guide: <https://abolfazlrwm.github.io/Nasim/api/>
- Source and issues: <https://github.com/Abolfazlrwm/Nasim>
- Changelog: <https://github.com/Abolfazlrwm/Nasim/blob/main/CHANGELOG.md>

Licensed under MIT.
