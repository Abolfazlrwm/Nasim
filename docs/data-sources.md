# Data sources

Every external data source in NASIM sits behind a provider interface. This
page records what we verified, when, and under which terms. Nothing here is
guessed; anything not verifiable is marked `TODO(verify)` and kept optional.

Last verification: 2026-12-03.

## Open-Meteo (weather + air quality) — primary provider

- **Forecast endpoint**: `https://api.open-meteo.com/v1/forecast`
  - Verified against the official OpenAPI spec in the upstream repository
    (`open-meteo/open-meteo`, `openapi/forecast.yml`).
  - `current` variables used: `temperature_2m`, `relative_humidity_2m`,
    `apparent_temperature`, `is_day`, `precipitation`, `weather_code`,
    `cloud_cover`, `wind_speed_10m`, `wind_direction_10m`.
  - `daily` variables used: `weather_code`, `temperature_2m_max`,
    `temperature_2m_min`, `precipitation_sum`, `precipitation_probability_max`,
    `wind_speed_10m_max`, `sunrise`, `sunset`, `uv_index_max`.
  - `forecast_days`: integer 0–16 per spec (we clamp to 1–16).
- **Air quality endpoint**: `https://air-quality-api.open-meteo.com/v1/air-quality`
  - Verified against `openapi/air-quality.yml`; `current` variables used:
    `pm10`, `pm2_5`, `carbon_monoxide`, `nitrogen_dioxide`, `sulphur_dioxide`,
    `ozone`, `us_aqi`.
  - Per-pollutant sub-indices (`us_aqi_pm2_5`, `us_aqi_pm10`,
    `us_aqi_nitrogen_dioxide`, `us_aqi_ozone`, `us_aqi_sulphur_dioxide`,
    `us_aqi_carbon_monoxide`) are **not listed in the spec yet** but were
    **verified against a live response** (recorded in
    `packages/core/tests/fixtures/open_meteo/air_quality_tehran.json`). They
    are treated as optional; absence degrades gracefully (no dominant
    pollutant) instead of failing.
- **AQI scale**: Open-Meteo computes `us_aqi` on the US EPA scale; we map
  categories with the standard EPA boundaries.
- **Honesty label**: the values are **model estimates** (chemistry-transport
  model), not ground stations. Every user-facing output must carry that note
  (`AirQuality.note_fa()`).
- **Free-tier terms** (from open-meteo.com terms, as verified at the date
  above): free for **non-commercial** use with a fair-use request budget
  (reported limits: ~10,000 requests/day and ~600 requests/minute per IP);
  attribution under **CC BY 4.0** is required. Commercial use requires their
  paid plan — NASIM therefore treats Open-Meteo as the non-commercial
  default. `TODO(verify)`: re-check the terms page when the hosted service
  (Phase 2) launches, and revisit if usage grows.
- **Reachability**: no API key, HTTPS, no CDN dependencies; reachable from
  Vercel and from Iran.
- **Weather codes**: WMO 4677 table (0–99), mapped to Persian labels in
  `nasim.weather.models.WMO_CONDITIONS`; unknown codes degrade to
  `UNKNOWN`.

### Fixture provenance note (honesty about recorded data)

- The **air-quality fixture** is a real recorded response (Tehran, 2026-12-03).
- The **forecast fixture** was built to the exact response schema of the
  official spec because the shared sandbox IP had exhausted the daily quota
  for the forecast endpoint during development. It is marked `TODO(verify)`
  in `docs/data-sources.md` (here) and is validated by the opt-in
  `pytest -m integration` live tests as soon as quota allows.

## GeoNames (city data)

- Source: `download.geonames.org` `cities15000` dump + `admin1CodesASCII.txt`.
- License: **CC BY 4.0** (attribution in `NOTICE.md` and
  `packages/core/src/nasim/data/ATTRIBUTION.md`).
- Used for: coordinates, populations, province codes of Iranian cities with
  population ≥ 40,000 (211 cities, all 31 provinces). Persian names are
  curated by the NASIM project; two stale province assignments were corrected
  (Tabas → South Khorasan after the 2013 county transfer, Fardis → Alborz).
- Stable id: GeoNames `geonameid`.

## IRIMO (Iran Meteorological Organization) — optional, later

- `irimo.ir` reportedly answers only to Iranian IPs, has no documented API,
  and its terms of service for programmatic access are unclear. It therefore
  **cannot** be a dependency of the hosted service.
- Plan (v0.2.0+): implement as an optional provider, disabled by default,
  enabled by `NASIM_IRIMO_ENABLED`, with an optional `NASIM_IRIMO_PROXY`,
  graceful fallback to Open-Meteo, and clear warnings. `TODO(verify)`:
  terms-of-service review before any automated access.

## Ganjoor (poetry) — later phase

- Local `hafez.json` for fal must come from a verified source with clear
  licensing; Ganjoor also exposes `api.ganjoor.net`. Public docs are
  inconsistent about authentication. Both stay behind an interface and are
  treated as optional until their licenses/terms are verified. Fal
  interpretations will be original NASIM texts, labeled as entertainment.

## Not used (and why)

- **Commercial weather APIs** — violate the 100%-free constraint.
- **Community proxy providers** — unmaintained, unclear licensing, privacy
  risk.
