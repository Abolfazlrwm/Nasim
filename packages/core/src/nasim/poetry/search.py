"""Persian search over the Hafez dataset (couplet-level, ranked).

Search folds text with :func:`nasim.text_fa.normalize_fa` **and removes
spaces** — editions of the divan differ in orthography (one writes
«می‌روی» with ZWNJ, another «می روی» with a plain space), so word-boundary
variants must not hide matches. Ranking: exact hemistich > hemistich
prefix > substring; ties keep dataset order (ghazal number, a stable,
predictable order). Phrase search is order-sensitive by design; word-level
ranking arrives with the MCP layer.
"""

from __future__ import annotations

from dataclasses import dataclass

from nasim.poetry.models import Poem
from nasim.poetry.repository import PoetryRepository
from nasim.text_fa import normalize_fa

_SCORE_EXACT = 100
_SCORE_PREFIX = 90
_SCORE_CONTAINS = 70


@dataclass(frozen=True)
class PoemHit:
    """One search hit: which ghazal, which couplet, what matched."""

    poem: Poem
    couplet_index: int  # 1-based
    hemistich: str
    score: int


def _fold(text: str) -> str:
    """Normalization for matching: Persian folding plus space removal."""
    return normalize_fa(text).replace(" ", "")


def _hemistichs(poem: Poem) -> list[tuple[int, str]]:
    """(couplet_index, hemistich) pairs, 1-based couplet numbering."""
    return [
        (index + 1, hemistich)
        for index, couplet in enumerate(poem.couplets)
        for hemistich in couplet
    ]


def search_poems(repository: PoetryRepository, query: str, limit: int = 10) -> list[PoemHit]:
    """Search all hemistichs for ``query``, best matches first."""
    limit = max(1, limit)
    norm_query = _fold(query)
    if not norm_query:
        return []

    scored: list[PoemHit] = []
    seen: set[tuple[int, int]] = set()  # (poem_id, couplet_index)
    for poem in repository.all():
        best_for_couplet: dict[int, tuple[int, str]] = {}
        for couplet_index, hemistich in _hemistichs(poem):
            norm = _fold(hemistich)
            if norm_query == norm:
                score = _SCORE_EXACT
            elif norm.startswith(norm_query):
                score = _SCORE_PREFIX
            elif norm_query in norm:
                score = _SCORE_CONTAINS
            else:
                continue
            # keep the highest score per couplet (the couplet is the hit unit)
            current = best_for_couplet.get(couplet_index)
            if current is None or score > current[0]:
                best_for_couplet[couplet_index] = (score, hemistich)
        for couplet_index, (score, hemistich) in best_for_couplet.items():
            key = (poem.id, couplet_index)
            if key not in seen:
                seen.add(key)
                scored.append(PoemHit(poem, couplet_index, hemistich, score))

    scored.sort(key=lambda hit: (-hit.score, hit.poem.id, hit.couplet_index))
    return scored[:limit]
