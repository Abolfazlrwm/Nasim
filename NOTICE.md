# NOTICE.md — attributions and third-party components

The NASIM source code is MIT-licensed (see LICENSE). This file lists the
third-party data and libraries NASIM bundles or fetches, with their own
licenses and credits; MIT covers our code only. It must be kept complete
whenever a dependency or data source changes.

## Distribution licenses

Each Python distribution declares an SPDX license expression (PEP 639)
that covers everything inside its wheel, and ships the matching license
files in `*.dist-info/licenses/`:

| Distribution | License expression | Why |
| --- | --- | --- |
| `nasim-core` | `MIT AND CC-BY-4.0 AND GPL-3.0-only` | GeoNames coordinates (CC BY 4.0) and the national city directory (GPL-3.0) ship in the wheel |
| `nasim-api` | `MIT AND OFL-1.1 AND CC-BY-4.0 AND GPL-3.0-only` | adds the Vazirmatn fonts (OFL-1.1) and the offline companion catalog |
| `nasim-mcp`, `nasim-client`, `nasim-tgbot` | `MIT` | code only |

## Bundled data

| Data | Source | License | Notes |
| --- | --- | --- | --- |
| `cities.json` (coordinates, population, province codes) | [GeoNames](https://www.geonames.org/) `cities15000` dump | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 211 Iranian cities; Persian names curated by NASIM; see `packages/core/src/nasim/data/ATTRIBUTION.md` |
| `hafez.json` (495 ghazals, 4,192 couplets) | Public-domain poems of Hafez; transcription chain: [mahmoud-eskandari/HafezFaalDatabase](https://github.com/mahmoud-eskandari/HafezFaalDatabase) (GPL-3.0) → [kavehbc/hafez](https://github.com/kavehbc/hafez) (MIT) → NASIM restructure | Poem texts: public domain; file redistributed freely with attribution (see ADR 0007) | Third-party interpretation texts are **not** bundled; NASIM's mood mapping and interpretations are original. Build script: `scripts/build_hafez_dataset.py` |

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
| tzdata (IANA time-zone data) | Apache-2.0 |
| fastapi | MIT |
| starlette | BSD-3-Clause |
| uvicorn | BSD-3-Clause |
| pydantic-settings | MIT |
| mcp (Model Context Protocol SDK) | MIT |
| hatchling (build) | MIT |
| uv (dev tool) | MIT OR Apache-2.0 |
| pytest, pytest-cov (dev) | MIT |
| ruff (dev) | MIT |
| mypy (dev) | MIT |
| pip-audit (dev) | Apache-2.0 |

Transitive dependencies inherit their own licenses; a full, generated review
happens at release time via `uv run pip-audit` and `uv tree`.

## National city directory

The administrative city directory is a separate GPL-3.0 dataset; GeoNames points require CC BY 4.0 attribution. See `packages/core/src/nasim/data/city-directory-license.txt` for sources and terms. The code license is unchanged.
