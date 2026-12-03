# NOTICE.md — attributions and third-party components

The NASIM source code is MIT-licensed (see LICENSE). This file lists the
third-party data and libraries NASIM bundles or fetches, with their own
licenses and credits; MIT covers our code only. It must be kept complete
whenever a dependency or data source changes.

## Bundled data

| Data | Source | License | Notes |
| --- | --- | --- | --- |
| `cities.json` (coordinates, population, province codes) | [GeoNames](https://www.geonames.org/) `cities15000` dump | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 211 Iranian cities; Persian names curated by NASIM; see `packages/core/src/nasim/data/ATTRIBUTION.md` |

## Fetched data (runtime)

| Source | License / terms | Used for |
| --- | --- | --- |
| [Open-Meteo](https://open-meteo.com/) forecast & air-quality APIs | Free for non-commercial use; data under CC BY 4.0 (attribution required) | weather, AQI (see docs/data-sources.md) |

## Algorithm credits

| Algorithm | Source | License | Notes |
| --- | --- | --- | --- |
| Jalali calendar conversion (`nasim.calendar_fa`) | [jalaali-js](https://github.com/jalaali/jalaali-js) by Behrang Noruzi Niya & contributors | MIT | Careful Python port including its truncating `div`/`mod` semantics; tested against Nowruz anchors and cross-validated against `jdatetime` |

## Python dependencies

| Package | License |
| --- | --- |
| httpx | BSD-3-Clause |
| pydantic | MIT |
| pydantic-core | MIT |
| hatchling (build) | MIT |
| uv (dev tool) | MIT OR Apache-2.0 |
| pytest, pytest-cov (dev) | MIT |
| ruff (dev) | MIT |
| mypy (dev) | MIT |
| pip-audit (dev) | Apache-2.0 |

Transitive dependencies inherit their own licenses; a full, generated review
happens at release time via `uv run pip-audit` and `uv tree`.
