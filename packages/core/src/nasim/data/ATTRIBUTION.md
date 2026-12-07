# Data attribution — bundled datasets

## cities.json

- Coordinates, populations and province codes: GeoNames
  (https://www.geonames.org), exported from the `cities15000` dump,
  filtered to Iranian populated places with population >= 40,000.
  License: Creative Commons Attribution 4.0 (CC BY 4.0).
- Persian city and province names: curated by the NASIM project
  (commonly accepted Persian spellings); province assignments follow
  GeoNames admin1 codes with two corrections for post-2010 boundary
  changes (Tabas -> South Khorasan, Fardis -> Alborz).
- Stable `id` field = GeoNames `geonameid` (traceable provenance).

Regenerate with: `python3 tools/build_cities.py --geonames <cities15000.txt> --admin1 <admin1CodesASCII.txt> --out packages/core/src/nasim/data/cities.json`

## hafez.json

- The ghazals of Hafez (495 ghazals, 4,192 couplets) are a **public
  domain** literary work (Hafez of Shiraz, 14th century CE).
- Digital transcription chain credited with thanks:
  1. [mahmoud-eskandari/HafezFaalDatabase](https://github.com/mahmoud-eskandari/HafezFaalDatabase)
     (GPL-3.0) — the digital couplet transcription.
  2. [kavehbc/hafez](https://github.com/kavehbc/hafez) (MIT) — structured
     republication used as the source of this file (full ghazals).
  3. NASIM — restructured into the documented schema
     (`scripts/build_hafez_dataset.py`), lines trimmed/whitespace-normalized,
     poem texts otherwise faithful.
- The `meaning` / `interpretation` texts of the source repos are **not**
  bundled (unclear provenance). The interpretation layer and mood mapping
  in `nasim.poetry` are NASIM-original.
- Licensing analysis and decision: docs/decisions/0007-hafez-dataset-licensing.md

Regenerate with: `python3 scripts/build_hafez_dataset.py` (input: the
downloaded `kavehbc/hafez` JSON, see the script docstring).

## iran_directory.json

The 1404 administrative directory contains 1,481 cities, not the 191 urban-zone records or villages. Source and coordinate attribution are in city-directory-license.txt.
