"""A random literary draw. No intention, name, date or private seed is collected."""

from __future__ import annotations

import json
import secrets
from functools import lru_cache
from importlib.resources import files

from pydantic import BaseModel

from nasim.poetry.repository import PoetryRepository


class VerseDraw(BaseModel):
    card_id: int
    poem_id: int
    verse_number: int
    lines: list[str]
    theme_fa: str
    interpretation_fa: str


@lru_cache(maxsize=1)
def _deck() -> tuple[list[list[int]], list[dict[str, str]]]:
    raw = files("nasim").joinpath("data/verse_readings.json").read_text(encoding="utf-8")
    data = json.loads(raw)
    return data["cards"], data["themes"]


def draw_verse(repo: PoetryRepository, previous: int | None = None) -> VerseDraw:
    cards, themes = _deck()
    exclude = previous is not None and 0 <= previous < len(cards)
    card = secrets.randbelow(len(cards) - int(exclude))
    if exclude and previous is not None and card >= previous:
        card += 1
    poem_id, verse, theme_id = cards[card]
    poem = repo.get(poem_id)
    theme = themes[theme_id]
    return VerseDraw(
        card_id=card,
        poem_id=poem_id,
        verse_number=verse,
        lines=poem.couplets[verse - 1],
        theme_fa=theme["title"],
        interpretation_fa=theme["reading"],
    )
