# Poetry

Hafez has been in NASIM since day one. The bundled dataset carries
**495 ghazals / 4,192 couplets** with public-domain texts and a fully
documented transcription chain (ADR 0007 — see
[dataset provenance](../poetry-dataset.md)). Every poem carries a mood
classification (شادی و بزم، عشق، حکمت و ...) used by the fal and the
weather matcher.

## The fal (فال حافظ)

```python
from nasim.poetry import PoetryRepository, fal_hafez, format_fal_fa

repo = PoetryRepository.from_package_data()

result = fal_hafez(repo, seed="مریم")  # personal, reproducible draw
print(result.poem.id, result.mood.label_fa)
print(result.interpretation_fa)  # NASIM's own interpretation
print(format_fal_fa(result))  # ready-to-send Persian text
```

The draw is **deterministic**: one ghazal per Jalali day (Tehran
time), and a personal `seed` derives a stable per-person draw — no
randomness, so the same person gets the same fal on the same day, and
tests never flake. Interpretations are NASIM's original writing with
an honest closing disclaimer (a mirror for today, not a prediction).

## Search, poem of the day, weather→poem

```python
from nasim.poetry import search_poems, poem_of_the_day, weather_poem

hits = search_poems(repo, "الا یا ایها الساقی", 3)  # orthography-insensitive
potd = poem_of_the_day(repo)  # same ghazal for everyone today

match = weather_poem(repo, forecast)  # ghazal matching current weather
print(match.weather_signal, match.reason_fa, match.matla_fa)
```

Search runs couplet-by-couplets over normalized text (ي/ی، ك/ک، ZWNJ
and diacritics all unify). `weather_poem` picks a ghazal whose mood
fits the current condition — rain, snow, sunshine, storm — and explains
its choice in `reason_fa`.

## Bring your own divan

The dataset ships bundled, but you can plug your own edition with the
documented JSON schema (see [poetry-dataset.md](../poetry-dataset.md)).
