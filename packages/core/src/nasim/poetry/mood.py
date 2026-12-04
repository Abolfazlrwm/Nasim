"""Transparent keyword-based mood detection over ghazals.

Each mood carries a Persian keyword list (matched against the
``normalize_fa``-ed text). A ghazal's moods are ranked by keyword hit
count; ties keep the enum order, so detection is fully deterministic and
explainable — NASIM avoids opaque ML classifiers on purpose.
"""

from __future__ import annotations

from nasim.enums import FaLabeledEnum
from nasim.poetry.models import Poem
from nasim.text_fa import normalize_fa


class Mood(FaLabeledEnum):
    """Recurring themes of Hafez's ghazals (NASIM's editorial taxonomy)."""

    LOVE = "love"
    JOY = "joy"
    PATIENCE = "patience"
    HOPE = "hope"
    MYSTICISM = "mysticism"
    WISDOM = "wisdom"
    NATURE = "nature"
    FREEDOM = "freedom"

    @property
    def label_fa(self) -> str:
        return _MOOD_LABELS_FA[self]


_MOOD_LABELS_FA: dict[Mood, str] = {
    Mood.LOVE: "عشق",
    Mood.JOY: "شادی و بزم",
    Mood.PATIENCE: "صبر بر دشواری",
    Mood.HOPE: "امید و نوید",
    Mood.MYSTICISM: "عرفان و حقیقت",
    Mood.WISDOM: "پند و حکمت",
    Mood.NATURE: "طبیعت و گل و بلبل",
    Mood.FREEDOM: "آزادگی و رندی",
}

_KEYWORDS_RAW: dict[Mood, tuple[str, ...]] = {
    Mood.LOVE: ("عشق", "عاشق", "دلبر", "یار", "معشوق", "دیدار", "کوش", "خط", "لب", "زلف"),
    Mood.JOY: ("شادی", "شاد", "می", "باده", "ساقی", "مطرب", "چنگ", "عروسی", "نوروز", "نوش"),
    Mood.PATIENCE: ("غم", "درد", "مصیبت", "محنت", "سختی", "دل تنگ", "جدایی", "بیدل", "زخم", "شب"),
    Mood.HOPE: ("امید", "مژده", "بازآ", "باز آی", "فردا", "وصال", "دعا", "رحمت", "صبح"),
    Mood.MYSTICISM: (
        "حقیقت",
        "پیر مغان",
        "رند",
        "صوفی",
        "توحید",
        "خدا",
        "عشق بازی",
        "خرقه",
        "صهبای",
        "مقام",
    ),
    Mood.WISDOM: ("عقل", "دانش", "دنیا", "دو روزه", "پند", "حکایت", "دروغ", "ریا", "حال", "زمانه"),
    Mood.NATURE: ("گل", "باغ", "بلبل", "بهار", "سبزه", "چمن", "بوی", "نسیم", "باران", "سرو"),
    Mood.FREEDOM: ("آزاد", "رندی", "قید", "اسیر", "سرنوشت", "تقدیر", "جاه", "سوز", "گدای"),
}

# normalized once at import: matches the normalization applied to verses
_KEYWORDS: dict[Mood, tuple[str, ...]] = {
    mood: tuple(normalize_fa(word) for word in words) for mood, words in _KEYWORDS_RAW.items()
}


def mood_scores(poem: Poem) -> list[tuple[Mood, int]]:
    """All moods with their keyword-hit counts, non-zero first, ranked.

    Deterministic: same poem → same ranking (enum order breaks ties).
    """
    text = normalize_fa(" ".join(hem for couplet in poem.couplets for hem in couplet))
    scores: list[tuple[Mood, int]] = []
    for mood in Mood:
        hits = sum(text.count(keyword) for keyword in _KEYWORDS[mood])
        if hits:
            scores.append((mood, hits))
    scores.sort(key=lambda item: (-item[1], list(Mood).index(item[0])))
    return scores


def dominant_mood(poem: Poem) -> Mood | None:
    """The strongest mood of a ghazal, or ``None`` when nothing matched."""
    scores = mood_scores(poem)
    return scores[0][0] if scores else None
