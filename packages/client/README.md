# nasim-client

A tiny, **dependency-free** Python client for the public
[NASIM HTTP API](https://abolfazlrwm.github.io/Nasim/api/) — the same
`/v1` surface the NASIM PWA consumes. Standard library only, hand-written
against the API's OpenAPI contract, and contract-tested against the real
FastAPI app in this repository.

## Usage

```python
from nasim_client import NasimClient, NasimApiError

nasim = NasimClient("https://your-nasim-host")  # default: urllib transport

nasim.weather("تهران")  # forecast for a city (Persian names OK)
nasim.air_quality("اهواز")  # US AQI + pollutants + honesty labels
nasim.alerts("شیراز", heat_c=42)  # your custom thresholds
nasim.daily_brief("قم")  # the daily brief
nasim.compare("تهران", "اصفهان")  # two cities side by side
nasim.fal(seed="my-seed")  # deterministic Hafez fal

try:
    nasim.weather("شهری-که-نیست")
except NasimApiError as error:
    print(error.status, error.code)  # 404 city_not_found
    print(error.message_fa)  # the API's honest Persian message
    print(error.request_id)  # correlate with server logs
```

Persian city names are quoted automatically. The transport is pluggable
(`NasimClient(transport=...)`), which is how the contract tests drive the
real API app in-process without a socket — see
`packages/client/tests/`.

## Contract guarantee

`packages/client/tests/test_client.py` asserts that every client method
targets a live OpenAPI operation of the current API — if a route moves
or an operation id changes, these tests fail before any caller can.

## National directory and intention draws

```python
page = nasim.search_directory("", province="فارس", has_coordinates=True, limit=10)
city = nasim.directory_city(page["cities"][0]["admin_id"])
first = nasim.draw_verse()
next_card = nasim.draw_verse(previous=first["card_id"])
# A configured model is required for chat. Sending the city is optional.
reply = nasim.chat("هوا چطور است؟", directory_id=city["admin_id"])
```

`next_offset` is `None` on the final page. Use `has_coordinates=False` for
cities without a documented point. Use `admin_id`, not the bookmark `id`,
for directory lookups and chat context.
