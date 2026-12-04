"""fal-e Hafez: one ghazal per Jalali day (per optional seed), interpreted.

Design decisions (visible on purpose):

- **Deterministic per day**: everyone who asks «فال امروز من» on the same
  day with the same seed gets the same ghazal — like opening the divan
  once a day. A personal ``seed`` (e.g. a name) gives each person their
  own fal on the same day.
- **Interpretations are NASIM-original**, short and general — not copied
  from any fal book — and every result says that fal does not decide
  your life. The mood of the ghazal is detected transparently
  (:mod:`nasim.poetry.mood`), and the interpretation text follows it.
- Days follow **Tehran time** (the divan's home), not the server clock.
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from nasim.calendar_fa import gregorian_to_jalali
from nasim.poetry.models import Poem
from nasim.poetry.mood import Mood, dominant_mood
from nasim.poetry.repository import PoetryRepository
from nasim.poetry.selection import stable_pick
from nasim.text_fa import to_persian_digits

_TEHRAN = ZoneInfo("Asia/Tehran")
_FAL_SALT = "nasim-fal-v1"

_CLOSING_FA = "فال حافظ آینه‌ی امروز توست، نه حکم فردایش؛ تصمیم‌های زندگی را خودت بگیر."


class FalResult(BaseModel):
    """One fal: the ghazal, its dominant mood, and an original interpretation."""

    poem: Poem
    mood: Mood
    date_fa: str
    matla_fa: str = Field(description="The opening couplet, formatted")
    interpretation_fa: str
    closing_fa: str = Field(default=_CLOSING_FA)


def _jalali_key(day: date) -> str:
    jalali = gregorian_to_jalali(day)
    return f"{jalali.year:04d}-{jalali.month:02d}-{jalali.day:02d}"


def fal_hafez(
    repository: PoetryRepository,
    *,
    seed: str | None = None,
    day: date | None = None,
) -> FalResult:
    """Draw today's fal (or a seeded personal fal) from the dataset.

    ``seed`` personalizes the draw (same day + same seed → same ghazal);
    ``day`` overrides the day (default: today in Tehran time).
    """
    effective_day = day or datetime.now(_TEHRAN).date()
    poem_count = len(repository)
    key = f"{_FAL_SALT}:{_jalali_key(effective_day)}:{seed or ''}"
    poem = repository.all()[stable_pick(key, poem_count)]

    mood = dominant_mood(poem) or Mood.WISDOM
    jalali = gregorian_to_jalali(effective_day)
    return FalResult(
        poem=poem,
        mood=mood,
        date_fa=jalali.format_fa(),
        matla_fa=poem.matla_fa,
        interpretation_fa=_INTERPRETATIONS_FA[mood],
    )


# NASIM-original interpretation texts, one per mood. Written for this
# project; deliberately general, kind, and non-fatalistic.
_INTERPRETATIONS_FA: dict[Mood, str] = {
    Mood.LOVE: (
        "این بیت‌ها بوی عشق می‌دهند؛ جای یک دل‌بستگی در زندگی‌ات تازه و پرنفس است. "
        "بر محبوبان و دوستانت وقت بگذار و دل‌ها را با محبت‌های کوچک نرم کن."
    ),
    Mood.JOY: (
        "نشانه‌های شادی و بزم در این بیت‌ها موج می‌زند؛ امروز روزِ کوچک‌جشن گرفتن است. "
        "یک دلیل ساده برای خوشحالی پیدا کن و آن را با کسانی که دوست‌شان داری تقسیم کن."
    ),
    Mood.PATIENCE: (
        "شب‌های تنگ و غم‌های بی‌مقصد در این بیت‌ها پیداست؛ کاری که پیش روی توست بی‌عجله، "
        "ولی پیوسته، پیش بردن است. سختی‌ها را به قطعه‌های کوچک تقسیم کن تا سبک شوند."
    ),
    Mood.HOPE: (
        "مژده و صبح در این بیت‌ها خانه کرده است؛ راهی که به نظر بسته می‌آمد، بند بندش باز می‌شود. "
        "امروز یک قدم کوچک به سوی آرزویی که به تعویق انداخته‌ای بردار."
    ),
    Mood.MYSTICISM: (
        "پشت این بیت‌ها یک پرسشِ بزرگ هست، نه یک پاسخ کوچک. امروز کمتر حرف بزن و بیشتر ببین؛ "
        "ظاهرها را جدی نگیر و دل را آرام نگه دار تا حقیقت خودش سر بزند."
    ),
    Mood.WISDOM: (
        "این بیت‌ها پند دارند، نه وعده؛ دنیا را دو روزه می‌خواهی یا ماندگار؟ "
        "امروز یک انتخابِ خردمندانه درباره‌ی پول، وقت یا آبرویت بهتر از صد نیت است."
    ),
    Mood.NATURE: (
        "گل و بلبل و نسیم امروز سهم توست؛ روح تو به یک نفس تازه در بیرون نیاز دارد. "
        "همین امروز، حتی پنج دقیقه، با طبیعت باش تا حافظ‌وار نرم شوی."
    ),
    Mood.FREEDOM: (
        "زنجیری در این بیت‌ها پیداست که نامش «باید» و «همیشه این‌طور بوده» است. "
        "امروز یک قدم به سوی ساده‌تر زیستن بردار و از قضاوت دیگران کمتر نگران باش."
    ),
}


def format_fal_fa(result: FalResult) -> str:
    """Human-readable Persian fal text, ready to print or send."""
    lines = [
        f"فال حافظ — {result.date_fa} (غزل {to_persian_digits(str(result.poem.id))})",
        result.matla_fa,
        "",
        f"حال و هوای غزل: {result.mood.label_fa}",
        result.interpretation_fa,
        result.closing_fa,
    ]
    return "\n".join(lines)
