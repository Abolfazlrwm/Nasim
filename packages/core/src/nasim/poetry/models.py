"""Typed models for the Hafez dataset (NASIM poetry schema v1)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class PoemSourceInfo(BaseModel):
    """Provenance metadata of the bundled dataset."""

    work: str
    transcription_chain: list[dict[str, str]]
    fetched: str
    note: str


class Poem(BaseModel):
    """One ghazal: a list of couplets (each couplet = two hemistichs)."""

    id: int = Field(ge=1)
    couplets: list[list[str]] = Field(min_length=1)

    @field_validator("couplets")
    @classmethod
    def couplets_are_pairs(cls, value: list[list[str]]) -> list[list[str]]:
        for index, couplet in enumerate(value):
            if len(couplet) != 2 or not couplet[0].strip() or not couplet[1].strip():
                raise ValueError(f"couplet {index} must be two non-empty hemistichs")
        return value

    @property
    def matla(self) -> list[str]:
        """The opening couplet (مطلع)."""
        return self.couplets[0]

    @property
    def matla_fa(self) -> str:
        """The opening couplet formatted as one line («مصرع ۱ ▚ مصرع ۲»)."""
        return f"{self.couplets[0][0]} / {self.couplets[0][1]}"

    def verse_fa(self, couplet_index: int) -> str:
        """One couplet formatted as a single line (1-based index)."""
        if not 1 <= couplet_index <= len(self.couplets):
            raise ValueError(f"couplet index {couplet_index} out of range")
        first, second = self.couplets[couplet_index - 1]
        return f"{first} / {second}"


class HafezDataset(BaseModel):
    """The full bundled dataset: metadata + all ghazals."""

    schema_version: int = Field(ge=1)
    description: str
    source: PoemSourceInfo
    poems: list[Poem] = Field(min_length=1)

    @field_validator("poems")
    @classmethod
    def ids_unique(cls, value: list[Poem]) -> list[Poem]:
        ids = [poem.id for poem in value]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate poem ids in dataset")
        return value
