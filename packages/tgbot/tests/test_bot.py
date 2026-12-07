"""Bot core tests — same data path as the app, honest Persian replies.

The bot is fed a RecordingAdapter (no network) and a FakeWeather
provider built from real pydantic models; the CityRepository is the
real bundled one, so «تهران» resolves exactly like it does in the PWA.
"""

from __future__ import annotations

import asyncio
import time
from datetime import UTC, date, datetime
from itertools import pairwise
from typing import Any

import pytest
from nasim_tgbot.adapters import BotApiAdapter
from nasim_tgbot.bot import NasimBot, format_current_fa, parse_command

from nasim.aqi.base import AirQualityProvider
from nasim.cities.repository import CityRepository, get_default_repository
from nasim.errors import ProviderError
from nasim.poetry import PoetryRepository
from nasim.weather import WeatherForecast, WeatherProvider
from nasim.weather.models import CurrentWeather, DailyForecast, condition_from_wmo


class RecordingAdapter(BotApiAdapter):
    """Records every send — never touches a network."""

    def __init__(self) -> None:
        self.sent: list[tuple[Any, str]] = []
        self.edits: list[tuple[Any, int, str]] = []
        self.answered: list[tuple[str, str | None]] = []
        self.markups: list[dict | None] = []

    async def send_message(
        self, chat_id: int | str, text: str, reply_markup: dict | None = None
    ) -> dict:
        self.sent.append((chat_id, text))
        self.markups.append(reply_markup)
        return {"ok": True}

    async def edit_message_text(self, chat_id: int | str, message_id: int, text: str) -> dict:
        self.edits.append((chat_id, message_id, text))
        return {"ok": True}

    async def answer_callback_query(self, callback_query_id: str, text: str | None = None) -> Any:
        self.answered.append((callback_query_id, text))
        return {"ok": True}


class FakeWeather(WeatherProvider):
    def get_forecast(self, lat: float, lon: float, days: int = 1) -> WeatherForecast:
        return WeatherForecast(
            lat=lat,
            lon=lon,
            timezone="Asia/Tehran",
            current=CurrentWeather(
                time=datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
                temperature_c=12.5,
                apparent_temperature_c=10.0,
                humidity_pct=45,
                wind_kmh=9.0,
                precipitation_mm=0.0,
                weather_code=1,
                condition=condition_from_wmo(1),
                is_day=True,
            ),
            daily=[
                DailyForecast(
                    date=date(2026, 12, 5),
                    weather_code=1,
                    condition=condition_from_wmo(1),
                    temperature_max_c=15.0,
                    temperature_min_c=6.0,
                    precipitation_sum_mm=0.0,
                    wind_max_kmh=14.0,
                )
            ],
            provider="fake",
            fetched_at=datetime(2026, 12, 5, 9, 0, tzinfo=UTC),
        )


class FakeAir(AirQualityProvider):
    def get_air_quality(self, lat: float, lon: float):  # pragma: no cover
        raise AssertionError("bot tests never reach the air provider directly")


class _UnavailableAir(AirQualityProvider):
    def get_air_quality(self, lat: float, lon: float):
        raise ProviderError("air-quality upstream is down")


class _SlowWeather(FakeWeather):
    """Blocks like a real provider waiting on HTTP."""

    def get_forecast(self, lat: float, lon: float, days: int = 1) -> WeatherForecast:
        time.sleep(0.4)
        return super().get_forecast(lat, lon, days)


@pytest.fixture()
def adapter() -> RecordingAdapter:
    return RecordingAdapter()


@pytest.fixture()
def repo() -> CityRepository:
    return get_default_repository()


@pytest.fixture()
def bot(adapter: RecordingAdapter, repo: CityRepository) -> NasimBot:

    return NasimBot(
        adapter=adapter,
        cities=repo,
        weather=FakeWeather(),
        air=FakeAir(),
        poetry=PoetryRepository.from_package_data(),
    )


class TestParsing:
    def test_command_with_username_suffix(self) -> None:
        assert parse_command("/weather@nasim_weather_bot تهران") == (
            "/weather",
            "تهران",
        )

    def test_bare_command_and_plain_text(self) -> None:
        assert parse_command("/about") == ("/about", "")
        assert parse_command("سلام نسیم") == ("", "سلام نسیم")


class TestFormatting:
    def test_card_carries_persian_digits_and_honesty_line(self, repo) -> None:
        city = repo.get_by_name("تهران")
        forecast = FakeWeather().get_forecast(city.lat, city.lon, 1)
        text = format_current_fa(city, forecast)
        assert "تهران" in text
        assert "۱۲٫۵" in text  # Persian digits with Persian decimal mark
        assert "برآورد مدل" in text  # the caveat travels with the data


class TestCommandHandling:
    @pytest.mark.anyio
    async def test_weather_command_sends_the_card(
        self, bot: NasimBot, adapter: RecordingAdapter
    ) -> None:
        await bot.handle_update({"message": {"chat": {"id": 7}, "text": "/weather تهران"}})
        assert adapter.sent
        chat_id, text = adapter.sent[0]
        assert chat_id == 7
        assert "تهران" in text and "🌡" in text

    @pytest.mark.anyio
    async def test_unknown_city_is_an_honest_refusal(
        self, bot: NasimBot, adapter: RecordingAdapter
    ) -> None:
        await bot.handle_update({"message": {"chat": {"id": 7}, "text": "/weather ناکجاآباد"}})
        assert "پیدا نشد" in adapter.sent[0][1]

    @pytest.mark.anyio
    async def test_cities_replies_with_inline_keyboard(
        self, bot: NasimBot, adapter: RecordingAdapter
    ) -> None:
        await bot.handle_update({"message": {"chat": {"id": 7}, "text": "/cities شیراز"}})
        markup = adapter.markups[0]
        assert markup and markup["inline_keyboard"]
        first = markup["inline_keyboard"][0][0]
        assert first["callback_data"].startswith("city:")

    @pytest.mark.anyio
    async def test_callback_resolves_the_city(
        self, bot: NasimBot, adapter: RecordingAdapter
    ) -> None:
        await bot.handle_update(
            {
                "callback_query": {
                    "id": "q1",
                    "data": "city:تهران|تهران",
                    "message": {
                        "chat": {"id": 7},
                        "message_id": 99,
                        "text": "old",
                    },
                }
            }
        )
        assert adapter.edits and adapter.edits[0][1] == 99
        assert "تهران" in adapter.edits[0][2]
        assert adapter.answered == [("q1", None)]

    @pytest.mark.anyio
    async def test_unknown_command_gets_help(
        self, bot: NasimBot, adapter: RecordingAdapter
    ) -> None:
        await bot.handle_update({"message": {"chat": {"id": 7}, "text": "سلام"}})
        assert "فرمان را نمی‌شناسم" in adapter.sent[0][1]

    @pytest.mark.anyio
    async def test_brief_uses_the_app_formatter(
        self, adapter: RecordingAdapter, repo: CityRepository
    ) -> None:
        # The previous version of this test passed on the generic failure
        # reply; an AQI outage must still yield the real, honest brief.
        bot = NasimBot(
            adapter=adapter,
            cities=repo,
            weather=FakeWeather(),
            air=_UnavailableAir(),
            poetry=PoetryRepository.from_package_data(),
        )
        await bot.handle_update({"message": {"chat": {"id": 7}, "text": "/brief تهران"}})
        text = adapter.sent[0][1]
        assert text.startswith("بریف صبحگاهی — تهران")
        assert "عددی جایگزین نشده است" in text


class _UnchangedEditAdapter(RecordingAdapter):
    async def edit_message_text(self, chat_id: int | str, message_id: int, text: str) -> dict:
        from nasim_tgbot.adapters import BotApiError

        raise BotApiError(
            "editMessageText", "تماس Bot API ناموفق بود: Bad Request: message is not modified"
        )


class TestCallbackResilience:
    @pytest.mark.anyio
    async def test_tapping_the_same_city_twice_is_answered_not_raised(self, repo) -> None:
        adapter = _UnchangedEditAdapter()
        bot = NasimBot(
            adapter=adapter,
            cities=repo,
            weather=FakeWeather(),
            air=FakeAir(),
            poetry=PoetryRepository.from_package_data(),
        )
        message = {"chat": {"id": 7}, "message_id": 3, "text": "قبلی"}
        await bot.handle_update(
            {"callback_query": {"id": "q1", "data": "city:تهران|تهران", "message": message}}
        )
        assert adapter.answered == [("q1", None)]

    @pytest.mark.anyio
    async def test_malformed_callbacks_get_a_visible_answer(
        self, bot: NasimBot, adapter: RecordingAdapter
    ) -> None:
        await bot.handle_update({"callback_query": {"id": "q2", "data": None}})
        await bot.handle_update({"callback_query": {"id": "q3", "data": "city:تهران|تهران"}})
        await bot.handle_update({"message": {"text": "/about"}})
        assert [query for query, _ in adapter.answered] == ["q2", "q3"]
        assert all(text for _, text in adapter.answered)
        assert adapter.sent == []


class TestEventLoop:
    """The webhook runs inside the API's event loop; provider calls block."""

    @staticmethod
    async def _longest_stall_while(work: Any) -> float:
        beats: list[float] = []

        async def heartbeat() -> None:
            while True:
                beats.append(time.perf_counter())
                await asyncio.sleep(0.01)

        beat = asyncio.create_task(heartbeat())
        await asyncio.sleep(0)  # first beat before the work starts
        try:
            await work
        finally:
            beat.cancel()
        beats.append(time.perf_counter())
        return max(later - earlier for earlier, later in pairwise(beats))

    @pytest.mark.anyio
    @pytest.mark.parametrize(
        "update",
        [
            {"message": {"chat": {"id": 7}, "text": "/weather تهران"}},
            {"message": {"chat": {"id": 7}, "text": "/brief تهران"}},
            {
                "callback_query": {
                    "id": "q1",
                    "data": "city:تهران|تهران",
                    "message": {"chat": {"id": 7}, "message_id": 3, "text": "قبلی"},
                }
            },
        ],
        ids=["weather", "brief", "city-callback"],
    )
    async def test_slow_upstreams_do_not_stall_other_requests(
        self, update: dict[str, Any], adapter: RecordingAdapter, repo: CityRepository
    ) -> None:
        bot = NasimBot(
            adapter=adapter,
            cities=repo,
            weather=_SlowWeather(),
            air=_UnavailableAir(),
            poetry=PoetryRepository.from_package_data(),
        )
        stall = await self._longest_stall_while(bot.handle_update(update))
        assert adapter.sent or adapter.edits  # the reply was still delivered
        # Inline provider calls froze the loop for the whole 0.4 s.
        assert stall < 0.2, f"event loop stalled for {stall:.2f} s"
