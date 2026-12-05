"""Tests for the chat engine, quota, and providers — no network."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest

from nasim.chat import (
    MAX_MESSAGE_CHARS,
    MAX_REPLY_CHARS,
    ChatContext,
    ChatEngine,
    ChatQuotaError,
    ChatTurn,
    DailyQuota,
    EchoChatProvider,
    GeminiChatProvider,
    OpenRouterChatProvider,
    build_chat_provider,
    context_block,
)
from nasim.errors import ChatDisabledError, NasimError, ProviderError

TEHRAN = ZoneInfo("Asia/Tehran")


class StreamingProvider:
    """Test double: yields canned deltas, records nothing, can fail mid-stream."""

    name = "streaming"
    model = "streaming-1"

    def __init__(self, deltas: list[str] | None = None, fail_after: int = -1) -> None:
        self.deltas = deltas if deltas is not None else ["س", "لام", "، دنیا"]
        self.fail_after = fail_after

    def complete(self, system_fa, turns, *, max_tokens=300):
        return "".join(self.deltas)

    def complete_stream(self, system_fa, turns, *, max_tokens=300):
        for index, delta in enumerate(self.deltas):
            if self.fail_after >= 0 and index >= self.fail_after:
                from nasim.errors import ProviderError

                raise ProviderError("stream broke mid-flight")
            yield delta


def tehran_clock(year: int, month: int, day: int, hour: int = 12):
    fixed = datetime(year, month, day, hour, 0, 0, tzinfo=TEHRAN)
    return lambda: fixed


class RecordingProvider:
    """Test double: records the turns it receives, answers a fixed reply."""

    name = "recording"
    model = "recording-1"

    def __init__(self, reply: str = "پاسخ آزمایشی") -> None:
        self.reply = reply
        self.calls: list[tuple[str, list[ChatTurn], int]] = []

    def complete(self, system_fa: str, turns: list[ChatTurn], *, max_tokens: int = 300) -> str:
        self.calls.append((system_fa, list(turns), max_tokens))
        return self.reply


# ---------- quota ----------


class TestDailyQuota:
    def test_ten_per_identity_then_refused(self) -> None:
        quota = DailyQuota(per_identity=10, global_budget=100, clock=tehran_clock(2026, 12, 4))
        for _ in range(10):
            decision = quota.try_spend("ip-1")
            assert decision.allowed
        assert quota.try_spend("ip-1").allowed is False
        assert quota.try_spend("ip-1").reason == "identity"

    def test_identities_are_independent(self) -> None:
        quota = DailyQuota(per_identity=1, global_budget=100, clock=tehran_clock(2026, 12, 4))
        assert quota.try_spend("a").allowed
        assert quota.try_spend("a").allowed is False
        assert quota.try_spend("b").allowed

    def test_jalali_day_reset_at_tehran_midnight(self) -> None:
        # 1405/09/13 evening → 1405/09/14 next day: counters must reset
        state = {"now": datetime(2026, 12, 4, 23, 59, tzinfo=TEHRAN)}
        quota = DailyQuota(per_identity=1, global_budget=100, clock=lambda: state["now"])
        assert quota.day_fa() == "1405/09/13"
        assert quota.try_spend("u").allowed
        assert quota.try_spend("u").allowed is False
        state["now"] = datetime(2026, 12, 5, 0, 1, tzinfo=TEHRAN)
        assert quota.day_fa() == "1405/09/14"
        assert quota.try_spend("u").allowed

    def test_global_budget_refuses_everyone(self) -> None:
        quota = DailyQuota(per_identity=10, global_budget=2, clock=tehran_clock(2026, 12, 4))
        assert quota.try_spend("a").allowed
        assert quota.try_spend("a").allowed
        decision = quota.try_spend("b")
        assert decision.allowed is False
        assert decision.reason == "budget"

    def test_peek_does_not_spend(self) -> None:
        quota = DailyQuota(per_identity=3, global_budget=100, clock=tehran_clock(2026, 12, 4))
        quota.try_spend("u")
        assert quota.peek("u") == 2
        assert quota.peek("u") == 2
        assert quota.budget_left() == 99


# ---------- engine ----------


class TestChatEngine:
    def test_reply_spends_quota_and_returns_provenance(self) -> None:
        provider = RecordingProvider("امروز هوای تهران صاف است.")
        engine = ChatEngine(provider, DailyQuota(clock=tehran_clock(2026, 12, 4)))
        reply = engine.reply("امروز چقدر گرم است؟", identity="ip-1", context=ChatContext("تهران"))
        assert reply.reply_fa == "امروز هوای تهران صاف است."
        assert reply.provider == "recording"
        assert reply.remaining_today == 9
        system, turns, max_tokens = provider.calls[0]
        assert "نسیم" in system
        assert turns[-1].role == "user"
        assert "سؤال کاربر" in turns[-1].content
        assert max_tokens == 300

    def test_context_lines_land_in_the_prompt(self) -> None:
        provider = RecordingProvider()
        engine = ChatEngine(provider, DailyQuota(clock=tehran_clock(2026, 12, 4)))
        context = ChatContext(
            city_label_fa="اهواز",
            condition_fa="آفتابی",
            temp_c=44.4,
            aqi_value=178,
            aqi_label_fa="ناسالم",
        )
        engine.reply("چیکار کنم؟", identity="ip", context=context)
        text = provider.calls[0][1][-1].content
        assert "شهر: اهواز" in text
        assert "دما: 44 درجه" in text
        assert "178" in text

    def test_context_block_without_context_is_honest(self) -> None:
        assert "عدد نساز" in context_block(None)

    def test_empty_and_long_messages_are_persian_errors(self) -> None:
        engine = ChatEngine(RecordingProvider(), DailyQuota(clock=tehran_clock(2026, 12, 4)))
        with pytest.raises(NasimError) as empty:
            engine.reply("   ", identity="ip")
        assert "خالی" in empty.value.user_message_fa
        with pytest.raises(NasimError) as long:
            engine.reply("حرف" * (MAX_MESSAGE_CHARS // 2 + 10), identity="ip")
        assert str(MAX_MESSAGE_CHARS) in long.value.user_message_fa

    def test_validation_failure_spends_no_quota(self) -> None:
        quota = DailyQuota(clock=tehran_clock(2026, 12, 4))
        engine = ChatEngine(RecordingProvider(), quota)
        with pytest.raises(NasimError):
            engine.reply("", identity="ip")
        assert quota.peek("ip") == quota.per_identity

    def test_history_is_capped_to_four_turns(self) -> None:
        provider = RecordingProvider()
        engine = ChatEngine(provider, DailyQuota(clock=tehran_clock(2026, 12, 4)))
        history = [
            ChatTurn(role, f"{label}{i}")
            for i in range(6)
            for role, label in (("user", "س"), ("assistant", "ج"))
        ]
        engine.reply("سؤال تازه", identity="ip", history=history)
        turns = provider.calls[0][1]
        assert len(turns) == 8 + 1  # capped history (4 exchanges = 8 msgs) + fresh
        assert turns[0].content == "س2"

    def test_reply_is_hard_capped(self) -> None:
        provider = RecordingProvider("ن" * 5000)
        engine = ChatEngine(provider, DailyQuota(clock=tehran_clock(2026, 12, 4)))
        assert len(engine.reply("سلام", identity="ip").reply_fa) == MAX_REPLY_CHARS

    def test_quota_exhaustion_raises_persian_error(self) -> None:
        provider = RecordingProvider()
        quota = DailyQuota(per_identity=1, global_budget=10, clock=tehran_clock(2026, 12, 4))
        engine = ChatEngine(provider, quota)
        engine.reply("اول", identity="ip")
        with pytest.raises(ChatQuotaError) as err:
            engine.reply("دوم", identity="ip")
        assert "۱۰ پیام در روز" in err.value.user_message_fa
        assert "نیمه‌شب" in err.value.reset_hint_fa

    def test_global_budget_error_names_the_service(self) -> None:
        quota = DailyQuota(per_identity=10, global_budget=0, clock=tehran_clock(2026, 12, 4))
        engine = ChatEngine(RecordingProvider(), quota)
        with pytest.raises(ChatQuotaError) as err:
            engine.reply("سلام", identity="ip")
        assert "کل سرویس" in err.value.user_message_fa

    def test_disabled_engine_raises_honest_error(self) -> None:
        engine = ChatEngine(None, DailyQuota(clock=tehran_clock(2026, 12, 4)))
        with pytest.raises(ChatDisabledError) as err:
            engine.reply("سلام", identity="ip")
        assert "NASIM_CHAT_API_KEY" in err.value.user_message_fa


# ---------- providers (httpx.MockTransport, no network) ----------


def _fake_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler), timeout=5)


class TestGeminiProvider:
    def test_success_parses_candidate_parts(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert "generateContent" in str(request.url)
            assert request.headers["x-goog-api-key"] == "test-key"
            body = request.read()
            assert b"systemInstruction" in body
            return httpx.Response(
                200, json={"candidates": [{"content": {"parts": [{"text": "پاسخ"}]}}]}
            )

        provider = GeminiChatProvider("test-key", client=_fake_client(handler))
        text = provider.complete("سیستم", [ChatTurn("user", "سلام")])
        assert text == "پاسخ"

    def test_blocked_prompt_raises(self) -> None:
        provider = GeminiChatProvider(
            "k",
            client=_fake_client(
                lambda request: httpx.Response(
                    200, json={"promptFeedback": {"blockReason": "SAFETY"}}
                )
            ),
        )
        with pytest.raises(ProviderError):
            provider.complete("s", [ChatTurn("user", "x")])

    def test_429_is_not_retried(self) -> None:
        sleeps: list[float] = []
        provider = GeminiChatProvider(
            "k",
            client=_fake_client(lambda request: httpx.Response(429, json={})),
            sleep=sleeps.append,
        )
        with pytest.raises(ProviderError):
            provider.complete("s", [ChatTurn("user", "x")])
        assert sleeps == []

    def test_503_retries_then_raises(self) -> None:
        provider = GeminiChatProvider(
            "k",
            client=_fake_client(lambda request: httpx.Response(503, json={})),
            sleep=lambda _s: None,
        )
        with pytest.raises(ProviderError):
            provider.complete("s", [ChatTurn("user", "x")])


class TestOpenRouterProvider:
    def test_success_and_bearer_auth(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["Authorization"] == "Bearer test-key"
            assert b"openrouter/free" in request.read()
            return httpx.Response(200, json={"choices": [{"message": {"content": "پاسخ آزاد"}}]})

        provider = OpenRouterChatProvider("test-key", client=_fake_client(handler))
        assert provider.complete("s", [ChatTurn("user", "سلام")]) == "پاسخ آزاد"

    def test_error_body_raises(self) -> None:
        provider = OpenRouterChatProvider(
            "k",
            client=_fake_client(
                lambda request: httpx.Response(
                    402, json={"error": {"code": 402, "message": "insufficient credits"}}
                )
            ),
        )
        with pytest.raises(ProviderError):
            provider.complete("s", [ChatTurn("user", "x")])


# ---------- factory ----------


class TestBuildChatProvider:
    def test_echo_needs_no_key(self) -> None:
        provider = build_chat_provider("echo", None)
        assert isinstance(provider, EchoChatProvider)
        assert "(حالت آزمایشی)" in provider.complete("s", [ChatTurn("user", "تست")])

    def test_key_is_required_for_real_providers(self) -> None:
        with pytest.raises(ValueError):
            build_chat_provider("gemini", None)
        with pytest.raises(ValueError):
            build_chat_provider("openrouter", "")

    def test_unknown_provider(self) -> None:
        with pytest.raises(ValueError):
            build_chat_provider("chatgpt", "k")


# ---------- streaming (v1.4.0) ----------


class TestReplyStream:
    def _engine(self, provider, per_identity=10, budget=100):
        return ChatEngine(
            provider,
            DailyQuota(
                per_identity=per_identity, global_budget=budget, clock=tehran_clock(2026, 12, 4)
            ),
        )

    def test_deltas_join_to_the_full_answer_and_spend_once(self) -> None:
        engine = self._engine(StreamingProvider(["سلام، ", "دنیا"]))
        first = engine.reply_stream("سلام", identity="ip")
        assert first.provider == "streaming"
        assert first.remaining_today == 9
        assert "".join(first.chunks) == "سلام، دنیا"
        second = engine.reply_stream("سلام", identity="ip")
        assert second.remaining_today == 8

    def test_echo_stream_matches_non_streaming_reply(self) -> None:
        engine = self._engine(EchoChatProvider())
        streamed = "".join(engine.reply_stream("چیه؟", identity="ip").chunks)
        assert streamed == engine.reply("چیه؟", identity="ip").reply_fa

    def test_mid_stream_failure_raises_provider_error(self) -> None:
        engine = self._engine(StreamingProvider(fail_after=2))
        streamed = engine.reply_stream("سلام", identity="ip")
        it = streamed.chunks
        assert next(it) == "س"  # partial output arrives first…
        assert next(it) == "لام"
        with pytest.raises(ProviderError):
            next(it)  # …then the honest failure

    def test_hard_cap_applies_to_streamed_text(self) -> None:
        engine = self._engine(StreamingProvider(["ن" * 100] * 30))
        assert len("".join(engine.reply_stream("سلام", identity="ip").chunks)) == MAX_REPLY_CHARS

    def test_gate_errors_come_before_any_chunk(self) -> None:
        engine = self._engine(EchoChatProvider())
        with pytest.raises(NasimError):
            engine.reply_stream("", identity="ip")
        quota = DailyQuota(per_identity=1, global_budget=10, clock=tehran_clock(2026, 12, 4))
        engine = ChatEngine(EchoChatProvider(), quota)
        engine.reply_stream("اول", identity="ip")
        with pytest.raises(ChatQuotaError):
            engine.reply_stream("دوم", identity="ip")

    def _gemini_stream(self, events: list[str], status: int = 200) -> GeminiChatProvider:
        def handler(request: httpx.Request) -> httpx.Response:
            assert "streamGenerateContent" in str(request.url)
            assert request.headers["x-goog-api-key"] == "test-key"
            return httpx.Response(status, content=(event.encode() + b"\n\n" for event in events))

        return GeminiChatProvider("test-key", client=_fake_client(handler))

    def test_gemini_sse_deltas(self) -> None:
        provider = self._gemini_stream(
            [
                'data: {"candidates":[{"content":{"parts":[{"text":"امروز"}]}}]}',
                'data: {"candidates":[{"content":{"parts":[{"text":" هوای تهران"}]}}]}',
            ]
        )
        assert list(provider.complete_stream("s", [ChatTurn("user", "x")])) == [
            "امروز",
            " هوای تهران",
        ]

    def test_gemini_error_event_raises(self) -> None:
        provider = self._gemini_stream(['data: {"error":{"message":"quota"}}'])
        with pytest.raises(ProviderError):
            list(provider.complete_stream("s", [ChatTurn("user", "x")]))

    def test_openrouter_sse_deltas_until_done(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert b'"stream":true' in request.read()
            events = [
                'data: {"choices":[{"delta":{"content":"صاف"}}]}\n\n',
                'data: {"choices":[{"delta":{"content":" است"}}]}\n\n',
                "data: [DONE]\n\n",
                'data: {"choices":[{"delta":{"content":"نباید بیاید"}}]}\n\n',
            ]
            return httpx.Response(200, content=(event.encode() for event in events))

        provider = OpenRouterChatProvider("test-key", client=_fake_client(handler))
        assert list(provider.complete_stream("s", [ChatTurn("user", "x")])) == ["صاف", " است"]


# ---- quota snapshot (v1.5.0, operator dashboard) ----


class TestQuotaSnapshot:
    def test_snapshot_shape_and_read_only(self) -> None:
        quota = DailyQuota(per_identity=10, global_budget=200, clock=tehran_clock(2026, 12, 4))
        quota.try_spend("ip-a")
        quota.try_spend("ip-a")
        quota.try_spend("ip-b")
        view = quota.snapshot()
        assert view["day_fa"] == "1405/09/13"
        assert view["global_spent"] == 3
        assert view["global_budget"] == 200
        assert view["spent_by_identity"] == {"ip-a": 2, "ip-b": 1}
        # mutating the copy changes nothing inside
        view["spent_by_identity"]["ip-a"] = 999
        assert quota.snapshot()["spent_by_identity"]["ip-a"] == 2

    def test_snapshot_reflects_day_roll(self) -> None:
        from datetime import datetime
        from zoneinfo import ZoneInfo

        moment = {"now": datetime(2026, 12, 4, 12, tzinfo=ZoneInfo("Asia/Tehran"))}
        quota = DailyQuota(clock=lambda: moment["now"])
        quota.try_spend("ip-a")
        moment["now"] = datetime(2026, 12, 5, 12, tzinfo=ZoneInfo("Asia/Tehran"))
        view = quota.snapshot()
        assert view["day_fa"] == "1405/09/14"
        assert view["global_spent"] == 0 and view["spent_by_identity"] == {}
