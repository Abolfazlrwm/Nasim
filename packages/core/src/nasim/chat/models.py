"""Chat dataclasses and the limits that keep a free tier honest."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

MAX_MESSAGE_CHARS = 400
"""A chat message is a question, not a novel — and free tiers bill tokens."""

MAX_HISTORY_TURNS = 4
"""Only the last turns ride along; the API never stores conversations."""

MAX_REPLY_CHARS = 1200
"""Hard cap applied to whatever the model returns."""

MAX_REPLY_TOKENS = 300
"""Requested max output tokens — a chat bubble, not an essay."""

ChatRole = Literal["user", "assistant"]


@dataclass(slots=True, frozen=True)
class ChatTurn:
    """One message of conversation history (client-supplied, capped)."""

    role: ChatRole
    content: str


@dataclass(slots=True, frozen=True)
class ChatContext:
    """What the assistant knows about *now* — resolved from real providers
    by the API layer and injected into the prompt as Persian lines."""

    city_label_fa: str
    condition_fa: str | None = None
    temp_c: float | None = None
    aqi_value: int | None = None
    aqi_label_fa: str | None = None
    verdict_fa: str | None = None  # should_i-style verdict, if computed

    def lines_fa(self) -> list[str]:
        lines = [f"شهر: {self.city_label_fa}"]
        if self.temp_c is not None:
            lines.append(f"دما: {round(self.temp_c)} درجه سلسیوس")
        if self.condition_fa:
            lines.append(f"وضعیت: {self.condition_fa}")
        if self.aqi_value is not None and self.aqi_label_fa:
            lines.append(f"شاخص کیفیت هوا: {self.aqi_value} ({self.aqi_label_fa})")
        if self.verdict_fa:
            lines.append(f"جمع‌بندی: {self.verdict_fa}")
        return lines


@dataclass(slots=True, frozen=True)
class ChatReply:
    """The assistant's answer, with honest provenance."""

    reply_fa: str
    provider: str
    model: str
    remaining_today: int  # per-identity quota left after this message


@dataclass(slots=True)
class StreamedReply:
    """A streaming variant of :class:`ChatReply` (v1.4.0).

    ``chunks`` yields text deltas once iteration starts; the quota is
    already spent when this object is handed out, so the meta block is
    final even before the first delta. Provider failures surface as
    :class:`~nasim.errors.ProviderError` raised *during* iteration —
    partial output is possible and callers must show an honest note
    instead of pretending the answer is complete.
    """

    chunks: Iterator[str]
    provider: str
    model: str
    remaining_today: int
