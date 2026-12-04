# Poetry dataset — schema v1 and how to plug in your own

NASIM bundles `packages/core/src/nasim/data/hafez.json` (495 ghazals /
4,192 couplets; public-domain texts, see
[ADR 0007](decisions/0007-hafez-dataset-licensing.md) and the in-package
[ATTRIBUTION.md](../packages/core/src/nasim/data/ATTRIBUTION.md)).
Any dataset following the same JSON schema can replace it:

```python
from nasim.poetry import PoetryRepository

repo = PoetryRepository.from_json(open("my-divan.json", encoding="utf-8").read())
```

**You are responsible for the license of any dataset you load yourself.**
Good sources to evaluate: Ganjoor (ganjoor.net — its data repo currently
ships without a LICENSE file), printed editions you digitize yourself
(best: fully yours), or the credited fal databases in NOTICE.md.

## Schema (v1)

```json
{
  "schema_version": 1,
  "description": "…",
  "source": {
    "work": "…",
    "transcription_chain": [{"repo": "…", "license": "…", "role": "…", "url": "…"}],
    "fetched": "2026-12-04",
    "note": "…"
  },
  "poems": [
    {
      "id": 1,
      "couplets": [
        ["مصرع اول", "مصرع دوم"],
        ["مصرع اول بیت دوم", "مصرع دوم بیت دوم"]
      ]
    }
  ]
}
```

Validation rules (pydantic, enforced on load):

- `schema_version` ≥ 1; `poems` non-empty; `poem.id` unique, ≥ 1.
- every couplet is exactly **two non-empty hemistichs**.
- `source.transcription_chain` — list (possibly empty); keep real credits
  when you redistribute.

`PoetryRepository.from_json` raises pydantic validation errors on bad
input; nothing is silently repaired.

## Behavior notes

- Search folds Arabic→Persian letters, digits, ZWNJ **and spaces**, so
  «می‌روی» matches a dataset written «می روی»; matching is phrase-based
  (order-sensitive) in v0.3.0.
- `fal_hafez`, `poem_of_the_day` and `weather_poem` are deterministic
  per day (Tehran time) + optional seed; `stable_pick` uses SHA-256 with
  rejection sampling (no modulo bias, no `random` state).
- Mood detection is keyword-based and transparent
  (`nasim.poetry.mood`); every mood has a NASIM-original interpretation
  text, and fal output always includes the non-fatalistic closing line.
