"""Index every real Hafez couplet against NASIM's original short literary readings."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "packages/core/src/nasim/data"


def tokens(text: str) -> set[str]:
    clean = "".join(c for c in text if unicodedata.category(c) != "Mn")
    clean = clean.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return set(re.findall(r"[آ-ی]+", clean))


def generate() -> str:
    themes = json.loads((ROOT / "tools/fal-themes.json").read_text(encoding="utf-8"))
    poems = json.loads((DATA / "hafez.json").read_text(encoding="utf-8"))["poems"]
    keywords = [set(theme["words"]) for theme in themes]
    cards = []
    for poem in poems:
        verses = [tokens(" ".join(pair)) for pair in poem["couplets"]]
        context = set.union(*verses)
        for verse_number, verse in enumerate(verses, 1):
            # Prefer motifs present in this couplet; only then use its ghazal's context.
            scores = [
                (len(verse & terms), len(context & terms), -i) for i, terms in enumerate(keywords)
            ]
            best = max(range(len(scores)), key=scores.__getitem__)
            if not any(scores[best][:2]):
                best = len(themes) - 1
            cards.append([poem["id"], verse_number, best])
    result = {
        "themes": [{"title": t["title"], "reading": t["reading"]} for t in themes],
        "cards": cards,
    }
    return json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n"


if __name__ == "__main__":
    (DATA / "verse_readings.json").write_text(generate(), encoding="utf-8", newline="\n")
