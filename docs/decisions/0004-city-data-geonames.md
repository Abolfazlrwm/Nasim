# ADR 0004 — City dataset provenance (GeoNames + curated Persian names)

- Status: accepted
- Date: 2026-12-03
- Scope: cities data

## Context

NASIM needs ~150+ Iranian cities with Persian + English names, province,
coordinates and population, with verifiable provenance and fuzzy Persian
search.

## Decision

- Coordinates, populations and province codes come from the **GeoNames
  `cities15000` dump** (CC BY 4.0), filtered to Iranian populated places
  with population ≥ 40,000 → **211 cities, all 31 provinces**.
- Persian city names are **curated by the project** (commonly accepted
  spellings) rather than scraped from untagged alternate-name fields, so
  quality is reviewable; the build tool prints a review table.
- Two stale GeoNames province assignments are corrected in the build script:
  Tabas → South Khorasan (2013 county transfer), Fardis → Alborz (2010
  province split).
- Stable `id` = GeoNames `geonameid` for traceability.
- The dataset is regenerable: `tools/build_cities.py` (GeoNames paths as
  arguments) rebuilds `src/nasim/data/cities.json`.
- Search normalization folds Arabic/Persian letter variants (ي/ی، ك/ک), alef
  hamza forms, teh marbuta, ZWNJ, tatweel, diacritics and Persian/Arabic
  digits; scoring is exact > prefix > substring > difflib fuzzy, with
  population as tie-breaker.

## Consequences

- Attribution lives in `NOTICE.md`, `data/ATTRIBUTION.md` and
  `docs/data-sources.md` (CC BY 4.0 requires it).
- Population threshold (40k) keeps the dataset useful but finite; lowering
  it later is a one-line change plus review.
- When `nasim.text_fa` lands (v0.2.0), `cities.normalize` moves there and
  re-exports keep the current import path stable.
