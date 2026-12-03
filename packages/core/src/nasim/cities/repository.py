"""City repository: loads ``cities.json`` and provides fuzzy Persian search."""

from __future__ import annotations

import difflib
import json
from importlib import resources

from nasim.cities.models import City
from nasim.cities.normalize import normalize_fa
from nasim.errors import CityNotFoundError

# Search scores. Exact normalized match wins, then Persian/English prefix,
# then substring, then fuzzy (typo-tolerant) matches above a conservative
# threshold. Population breaks ties so big cities rank first.
_SCORE_EXACT = 100
_SCORE_PREFIX = 90
_SCORE_CONTAINS = 80
_FUZZY_THRESHOLD = 0.78
_FUZZY_BASE = 60  # fuzzy score = _FUZZY_BASE + int(ratio * 20), so < prefix score


class CityRepository:
    """In-memory repository over the bundled ``cities.json`` dataset."""

    def __init__(self, cities: list[City]) -> None:
        self._cities = cities
        self._by_id: dict[int, City] = {city.id: city for city in cities}
        self._by_normalized: dict[str, list[City]] = {}
        for city in cities:
            for norm in {
                normalize_fa(city.name_fa),
                normalize_fa(city.name_en),
            }:
                self._by_normalized.setdefault(norm, []).append(city)

    @classmethod
    def from_package_data(cls) -> CityRepository:
        """Load the dataset bundled inside the ``nasim`` package."""
        data = resources.files("nasim").joinpath("data/cities.json")
        return cls.from_json(data.read_text(encoding="utf-8"))

    @classmethod
    def from_json(cls, raw: str) -> CityRepository:
        """Build a repository from ``cities.json`` content."""
        payload = json.loads(raw)
        cities = [City.model_validate(item) for item in payload["cities"]]
        return cls(cities)

    def all(self) -> list[City]:
        """All cities, ordered by population (descending)."""
        return list(self._cities)

    def provinces(self) -> list[str]:
        """Persian names of covered provinces, alphabetically sorted."""
        return sorted({c.province_fa for c in self._cities})

    def get_by_name(self, name_fa: str, province_fa: str | None = None) -> City:
        """Exact (normalized) lookup; raises :class:`CityNotFoundError`."""
        matches = list(self._by_normalized.get(normalize_fa(name_fa), []))
        if province_fa is not None:
            wanted = normalize_fa(province_fa)
            matches = [c for c in matches if normalize_fa(c.province_fa) == wanted]
        if not matches:
            raise CityNotFoundError(f"no city named {name_fa!r}")
        return max(matches, key=lambda c: c.population)

    def search(self, query: str, limit: int = 10) -> list[City]:
        """Fuzzy Persian/English search, best matches first.

        Matches Persian input despite Arabic/Persian letter variants, ZWNJ,
        Persian digits and common typos. Ties are broken by population.
        """
        limit = max(1, limit)
        norm_query = normalize_fa(query)
        if not norm_query:
            return []
        scored: list[tuple[int, City]] = []
        for norm, cities in self._by_normalized.items():
            score = _match_score(norm_query, norm)
            if score is None:
                continue
            for city in cities:
                # Same city can appear under both its fa and en keys; keep best.
                scored.append((score, city))
        best: dict[int, int] = {}
        for score, city in scored:
            if city.id not in best or score > best[city.id]:
                best[city.id] = score
        ranked = sorted(
            ((score, self._by_id[city_id]) for city_id, score in best.items()),
            key=lambda pair: (-pair[0], -pair[1].population),
        )
        return [city for _, city in ranked[:limit]]


def _match_score(query: str, candidate: str) -> int | None:
    """Score one normalized query against one normalized candidate name."""
    if query == candidate:
        return _SCORE_EXACT
    if candidate.startswith(query):
        return _SCORE_PREFIX
    if query in candidate:
        return _SCORE_CONTAINS
    ratio = difflib.SequenceMatcher(None, query, candidate).ratio()
    if ratio >= _FUZZY_THRESHOLD:
        return _FUZZY_BASE + int(ratio * 20)
    return None


_DEFAULT: CityRepository | None = None


def get_default_repository() -> CityRepository:
    """Process-wide default repository (loaded once, reused)."""
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = CityRepository.from_package_data()
    return _DEFAULT
