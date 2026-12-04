"""Dataset repository: loads ``hafez.json`` and answers lookups."""

from __future__ import annotations

import json
from importlib import resources

from nasim.poetry.models import HafezDataset, Poem


class PoetryRepository:
    """In-memory repository over the bundled Hafez dataset.

    The bundled texts are the public-domain ghazals of Hafez; see the
    dataset's own ``source`` metadata and NOTICE.md for the transcription
    chain. Any dataset following the same schema can be loaded instead via
    :meth:`from_json` (bring your own transcription, bring its license).
    """

    def __init__(self, dataset: HafezDataset) -> None:
        self._dataset = dataset
        self._by_id: dict[int, Poem] = {poem.id: poem for poem in dataset.poems}

    @classmethod
    def from_package_data(cls) -> PoetryRepository:
        """Load the dataset bundled inside the ``nasim`` package."""
        data = resources.files("nasim").joinpath("data/hafez.json")
        return cls.from_json(data.read_text(encoding="utf-8"))

    @classmethod
    def from_json(cls, raw: str) -> PoetryRepository:
        """Build a repository from ``hafez.json`` content."""
        payload = json.loads(raw)
        return cls(HafezDataset.model_validate(payload))

    def __len__(self) -> int:
        return len(self._by_id)

    def all(self) -> list[Poem]:
        """All ghazals, ordered by id."""
        return list(self._dataset.poems)

    @property
    def description(self) -> str:
        return self._dataset.description

    @property
    def source_info(self) -> dict[str, str]:
        """Provenance summary for honest attribution display."""
        return {
            "work": self._dataset.source.work,
            "fetched": self._dataset.source.fetched,
            "note": self._dataset.source.note,
        }

    def get(self, poem_id: int) -> Poem:
        """Lookup by ghazal number; raises :class:`KeyError` if missing."""
        return self._by_id[poem_id]

    def total_couplets(self) -> int:
        return sum(len(poem.couplets) for poem in self._dataset.poems)
