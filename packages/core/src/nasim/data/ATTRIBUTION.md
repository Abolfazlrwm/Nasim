# Data attribution — cities.json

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
