"""The chat engine: honest Persian prompt, context injection, quota gate.

The engine is deliberately boring: it validates, spends quota, builds a
capped prompt from a small Persian context block (resolved from REAL
providers by the API layer), and calls the chosen :class:`ChatProvider`.
No conversation storage, no persona beyond the system prompt, and the
model is told — in Persian — to admit uncertainty instead of inventing
weather data, because the whole service is honesty-first.
"""

from __future__ import annotations

from collections.abc import Iterator

from nasim.chat.context import ContextInput
from nasim.chat.models import (
    MAX_HISTORY_TURNS,
    MAX_MESSAGE_CHARS,
    MAX_REPLY_CHARS,
    MAX_REPLY_TOKENS,
    ChatContext,
    ChatReply,
    ChatTurn,
    StreamedReply,
)
from nasim.chat.providers import ChatProvider
from nasim.chat.quota import DailyQuota
from nasim.errors import ChatDisabledError, ChatQuotaError, NasimError

SYSTEM_PROMPT = (
    "تو «نسیم» هستی: دستیار فارسی‌زبانِ آب‌وهوا، کیفیت هوا، تصمیم‌های روزمره و "
    "اشعار حافظ برای سرویس NASIM. قواعد تو:\n"
    "1) فقط فارسی و فقط کوتاه و مفید پاسخ بده (حداکثر چند جمله).\n"
    "2) درباره‌ی داده‌های «داده‌شده در پرامپت» تنها از همان‌ها استفاده کن؛ عددی "
    "از آب‌وهوا یا کیفیت هوا از خودت نساز.\n"
    "3) اگر پاسخ در داده‌ها نیست، صادقانه بگو نمی‌دانی یا راهنمایی عمومی بده، "
    "بدون ادعای عدد.\n"
    "4) موضوع را در محدوده‌ی آب‌وهوا، هوا، پوشش، فعالیت، سفر درون‌شهری، حافظ و "
    "سرویس نسیم نگه دار؛ درخواست‌های بی‌ربط را مؤدبانه رد کن.\n"
    "5) هرگز محتوا‌ی خطرناک، متن نفرت‌آمیز یا توصیه‌ی پزشکی قطعی تولید نکن؛ "
    "برای سلامت، توصیه‌ی عمومی احتیاط + مراجعه به متخصص.\n"
    "6) خودت را مدل دیگری معرفی نکن؛ تو نسیم هستی."
)

QUESTION_PREFIX = "اطلاعات امروز:\n"
MESSAGE_LABEL = "\nسؤال کاربر: "


def context_block(context: ChatContext | None) -> str:
    if context is None:
        return "شهر انتخابی کاربر در دسترس نیست؛ پاسخ عمومی بده و عدد نساز."
    lines = context.lines_fa()
    return QUESTION_PREFIX + "\n".join(lines) if lines else QUESTION_PREFIX[:-1]


class ChatEngine:
    """One entry point: ``reply()`` — validate, spend, prompt, cap."""

    def __init__(
        self,
        provider: ChatProvider | None,
        quota: DailyQuota,
        *,
        max_message_chars: int = MAX_MESSAGE_CHARS,
        max_history_turns: int = MAX_HISTORY_TURNS,
        max_reply_tokens: int = MAX_REPLY_TOKENS,
    ) -> None:
        self.provider = provider
        self.quota = quota
        self.max_message_chars = max_message_chars
        self.max_history_turns = max_history_turns
        self.max_reply_tokens = max_reply_tokens

    def _validate(self, message: str, history: list[ChatTurn] | None) -> list[ChatTurn]:
        cleaned = " ".join(message.split())
        if not cleaned:
            raise NasimError("empty message", user_message_fa="پیام خالی است؛ سؤال‌تان را بنویسید.")
        if len(cleaned) > self.max_message_chars:
            raise NasimError(
                "message too long",
                user_message_fa=f"پیام بیش از {self.max_message_chars} نویسه است؛ کوتاه‌ترش کنید.",
            )
        kept = (history or [])[-2 * self.max_history_turns :]
        turns: list[ChatTurn] = []
        for turn in kept:
            if turn.role in ("user", "assistant") and turn.content.strip():
                turns.append(
                    ChatTurn(turn.role, " ".join(turn.content.split())[: self.max_message_chars])
                )
        return turns

    def _gate(
        self, message: str, history: list[ChatTurn] | None, identity: str
    ) -> tuple[ChatProvider, list[ChatTurn], int]:
        """Shared pre-flight: validate, spend quota — raise before any call.

        Returns the (narrowed) provider, the capped turns, and the
        remaining per-identity quota.
        """
        provider = self.provider
        if provider is None:
            raise ChatDisabledError()
        turns = self._validate(message, history)
        decision = self.quota.try_spend(identity)
        if not decision.allowed:
            error = ChatQuotaError(reason=decision.reason)
            if decision.reason == "budget":
                error.user_message_fa = "سهمیه‌ی روزانه‌ی کل سرویس پر شده است؛ فردا دوباره تلاش کنید."
            raise error
        return provider, turns, decision.remaining

    def _prompt_turns(
        self, message: str, turns: list[ChatTurn], context: ContextInput
    ) -> list[ChatTurn]:
        # Both reply paths reach this only after provider, input and quota checks.
        prompt = context_block(context() if callable(context) else context)
        turns.append(ChatTurn("user", prompt + MESSAGE_LABEL + " ".join(message.split())))
        return turns

    def reply(
        self,
        message: str,
        *,
        identity: str,
        context: ContextInput = None,
        history: list[ChatTurn] | None = None,
    ) -> ChatReply:
        provider, turns, remaining = self._gate(message, history, identity)
        turns = self._prompt_turns(message, turns, context)
        text = provider.complete(
            SYSTEM_PROMPT,
            turns,
            max_tokens=self.max_reply_tokens,
        )[:MAX_REPLY_CHARS].strip()
        return ChatReply(
            reply_fa=text,
            provider=provider.name,
            model=provider.model,
            remaining_today=remaining,
        )

    def reply_stream(
        self,
        message: str,
        *,
        identity: str,
        context: ContextInput = None,
        history: list[ChatTurn] | None = None,
    ) -> StreamedReply:
        """The streaming variant (v1.4.0): same gate, then SSE deltas.

        The quota is spent once, before the first delta; provider
        failures raise ProviderError during iteration — the API turns
        those into an honest SSE ``error`` event after any partial text.
        """
        provider, turns, remaining = self._gate(message, history, identity)
        turns = self._prompt_turns(message, turns, context)

        def chunks() -> Iterator[str]:
            total = 0
            for delta in provider.complete_stream(
                SYSTEM_PROMPT, turns, max_tokens=self.max_reply_tokens
            ):
                if total >= MAX_REPLY_CHARS:
                    return
                piece = delta[: MAX_REPLY_CHARS - total]
                total += len(piece)
                yield piece

        return StreamedReply(
            chunks=chunks(),
            provider=provider.name,
            model=provider.model,
            remaining_today=remaining,
        )
