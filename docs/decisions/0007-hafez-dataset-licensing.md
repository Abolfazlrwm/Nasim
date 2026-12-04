# ADR 0007 — Hafez dataset: public-domain texts, credited transcription chain

- Status: accepted
- Date: 2026-12-04
- Scope: poetry data licensing

## Context

v0.3.0 needs the Hafez ghazals bundled. Hafez's poetry (14th century) is
**public domain as a literary work**, but digital transcriptions are
community datasets with very different licenses:

- `ganjoor/ganjoor-data` — public export, **no LICENSE file** → default
  copyright terms; cannot be bundled under our "everything free" rule.
- `mahmoud-eskandari/HafezFaalDatabase` — **GPL-3.0** database of fal
  couplets.
- `kavehbc/hafez` — repo is **MIT** and contains the full 495 ghazals
  (4,192 couplets), with the transcription credited upstream to the
  eskandari database; its own fal `interpretation` texts have unclear
  provenance.
- `m0sen/hafez-poems-json` — MIT repo, but its 495 records are single
  couplets with heavy duplication (only 71 unique texts).

## Decision

1. **Bundle `data/hafez.json`** with the 495 ghazals (4,192 couplets),
   derived from `kavehbc/hafez` (MIT repo), crediting the full
   transcription chain (`mahmoud-eskandari/HafezFaalDatabase` →
   `kavehbc/hafez`) in the dataset metadata, NOTICE.md and
   ATTRIBUTION.md. The poem texts themselves are public domain; NASIM
   redistributes them with attribution and treats the data file as
   freely redistributable. No copyleft obligation is accepted on our code
   (which stays MIT) and none is imposed downstream on the poem texts
   (public domain cannot be relicensed by transcribers).
2. **Do not bundle** any third-party `meaning`/`interpretation` texts
   (provenance unclear). NASIM ships its own original interpretation
   layer: transparent keyword-based mood detection
   (`nasim.poetry.mood`) + eight NASIM-written interpretation texts.
3. **Pluggable loader**: `PoetryRepository.from_json` accepts any dataset
   following the documented schema (v1), so users can load Ganjoor or
   any other transcription themselves — with responsibility for checking
   that dataset's license. Documented in `docs/poetry-dataset.md`.
4. The dataset build script lives in `scripts/build_hafez_dataset.py`
   for provenance reproducibility.

## Consequences

- fal, poem-of-the-day, search and weather→poem work out of the box on
  the bundled data.
- Attribution must be kept whenever the dataset is regenerated.
- If NASIM ever wants *full* divan sections (rubaiyat, saqiname...),
  repeat this evaluation per source.
