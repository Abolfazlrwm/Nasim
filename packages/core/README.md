# nasim-core

Core library of **NASIM (نسیم)** — Persian-first weather, air quality and
Hafez poetry for people and AI.

- 211 Iranian cities (all 31 provinces) with fuzzy Persian search
- Live weather & US-EPA air quality (Open-Meteo, free, no API key)
- Transparent decision engine (`should_i`, `what_to_wear`)
- Exact dependency-free Jalali calendar + Persian text helpers
- Full Hafez dataset (495 ghazals): deterministic fal, couplet search,
  poem of the day, weather→poem matching
- Composition APIs: `nasim.brief.build_daily_brief`,
  `nasim.decision.compare_cities`

MIT licensed, fully open source — see the
[repository](https://github.com/Abolfazlrwm/Nasim) for the bilingual
README, the docs site, ADRs and privacy/security notes.
