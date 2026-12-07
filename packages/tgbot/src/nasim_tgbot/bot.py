"""The NASIM bot core — one command surface over the app's own data.

The bot does NOT have a second brain: it resolves cities through the
same bundled ``CityRepository``, fetches through the same
``WeatherProvider``, and formats through the same
``format_daily_brief_fa`` the PWA uses. What a user reads in Telegram
is what they would read in the app — one source of truth.

Persian UX rules (same honesty contract as the API):
- errors quote the API's own ``message_fa``;
- numbers use Persian digits (``_fa_num``);
- the model-estimate caveat travels with the data, not after it.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

from nasim.aqi import AirQualityProvider
from nasim.brief import build_daily_brief, format_daily_brief_fa
from nasim.cities import City, CityRepository
from nasim.errors import CityNotFoundError, NasimError
from nasim.poetry import PoetryRepository
from nasim.weather import WeatherForecast, WeatherProvider
from nasim_tgbot.adapters import BotApiAdapter, BotApiError

_HELP_FA = """نسیم در چت — آب‌وهوای ایران، فارسی:

/weather نام‌شهر — وضعیت الان + امروز
/brief نام‌شهر — بریفینگ کامل روز (آب‌وهوا، هوا، شعر حافظ)
/cities جست‌وجو — تا ۱۰ شهر با دکمه‌های انتخاب
/about — درباره‌ی نسیم و مرزهای صداقت

داده‌ها: Open-Meteo (برآورد مدل، نه ایستگاه زمینی) · شهرها: GeoNames
(معمولاً دقیق‌اند اما تضمینی نیستند)"""


def _fa_num(value: float | int, unit: str = "") -> str:
    """Persian digits for Persian sentences — same rule as the API."""
    text = f"{value:g}".translate(str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫"))
    return text + unit


def parse_command(text: str) -> tuple[str, str]:
    """``/weather تهران`` → ``("weather", "تهران")``; non-commands → ``("", text)``."""
    if not text.startswith("/"):
        return "", text.strip()
    parts = text.split(maxsplit=1)
    command = parts[0].split("@")[0].lower()  # /weather@nasimbot → /weather
    argument = parts[1].strip() if len(parts) > 1 else ""
    return command, argument


def format_current_fa(city: City, forecast: Any) -> str:
    """One city, current conditions + today — compact chat card."""
    current = forecast.current
    today = forecast.daily[0] if forecast.daily else None
    lines = [
        f"🏙 {city} — الان",
        f"🌡 دما: {_fa_num(current.temperature_c, '°')} "
        f"(احساس واقعی {_fa_num(current.apparent_temperature_c, '°')})",
        f"☁️ {current.condition.label_fa} · 💧 رطوبت {_fa_num(current.humidity_pct, '٪')}",
        f"💨 باد: {_fa_num(current.wind_kmh, ' km/h')}",
    ]
    if today is not None:
        chance = (
            f" (احتمال {_fa_num(today.precipitation_probability_pct, '٪')})"
            if today.precipitation_probability_pct is not None
            else ""
        )
        lines.append(
            f"📊 امروز: {_fa_num(today.temperature_min_c, '°')} تا "
            f"{_fa_num(today.temperature_max_c, '°')} · بارش "
            f"{_fa_num(today.precipitation_sum_mm, ' mm')}{chance}"
        )
    lines.append("_برآورد مدل است، نه ایستگاه زمینی._")
    return "\n".join(lines)


class NasimBot:
    """Transport-agnostic command core; the adapter only sends text."""

    def __init__(
        self,
        adapter: BotApiAdapter,
        cities: CityRepository,
        weather: WeatherProvider,
        air: AirQualityProvider,
        poetry: PoetryRepository,
    ) -> None:
        self._adapter = adapter
        self._cities = cities
        self._weather = weather
        self._air = air
        self._poetry = poetry

    async def handle_update(self, update: dict[str, Any]) -> None:
        message = update.get("message")
        if message and message.get("text"):
            await self._handle_message(message)
            return
        callback = update.get("callback_query")
        if callback:
            await self._handle_callback(callback)

    async def _handle_message(self, message: dict[str, Any]) -> None:
        chat_id = (message.get("chat") or {}).get("id")
        if chat_id is None:
            return
        command, argument = parse_command(message["text"] or "")
        try:
            if command in ("/start", "/help"):
                await self._send(chat_id, _HELP_FA)
            elif command == "/about":
                await self._send(chat_id, self._about_text())
            elif command == "/weather":
                await self._send_weather(chat_id, argument)
            elif command == "/brief":
                await self._send_brief(chat_id, argument)
            elif command == "/cities":
                await self._send_city_suggestions(chat_id, argument)
            else:
                await self._send(
                    chat_id,
                    "فرمان را نمی‌شناسم.\n\n" + _HELP_FA,
                )
        except CityNotFoundError as error:
            await self._send(
                chat_id,
                f"⚠️ {error.user_message_fa}\nامتحان کنید: /cities جست‌وجو",
            )
        except NasimError as error:
            await self._send(chat_id, f"⚠️ {error.user_message_fa}")
        except Exception:  # never leak a traceback into a chat
            await self._send(
                chat_id,
                "⚠️ پردازش درخواست شکست خورد. دوباره تلاش کنید؛ اگر تکرار شد، "
                "این یک باگ است — گزارشش کنید.",
            )

    async def _forecast(self, city: City) -> WeatherForecast:
        """Today's forecast without blocking the event loop.

        Weather providers are synchronous and block on HTTP for up to their
        timeout. The webhook runs inside the API's event loop, so calling
        them inline would stall every other request the server is handling.
        """
        return await asyncio.to_thread(self._weather.get_forecast, city.lat, city.lon, days=1)

    async def _send_weather(self, chat_id: int | str, name: str) -> None:
        if not name:
            await self._send(
                chat_id,
                "نام شهر را بنویسید، مثلاً:\n/weather تهران\n/cities شیراز",
            )
            return
        city = self._cities.get_by_name(name)
        forecast = await self._forecast(city)
        await self._send(chat_id, format_current_fa(city, forecast))

    async def _send_brief(self, chat_id: int | str, name: str) -> None:
        if not name:
            await self._send(
                chat_id,
                "نام شهر را بنویسید، مثلاً:\n/brief اصفهان",
            )
            return
        city = self._cities.get_by_name(name)
        # The providers block on HTTP; compose the brief off the event loop.
        brief = await asyncio.to_thread(
            build_daily_brief,
            city.name_fa,
            cities=self._cities,
            weather=self._weather,
            air=self._air,
            poetry=self._poetry,
            province_fa=city.province_fa,
        )
        await self._send(chat_id, format_daily_brief_fa(brief))

    async def _send_city_suggestions(self, chat_id: int | str, query: str) -> None:
        if not query:
            await self._send(chat_id, "بخشی از نام شهر را بنویسید، مثلاً:\n/cities رشت")
            return
        found = self._cities.search(query, limit=10)
        if not found:
            await self._send(chat_id, "شهری با این نام پیدا نشد — بخش دیگری از نام را امتحان کنید.")
            return
        keyboard = [
            [{"text": str(city), "callback_data": f"city:{city.name_fa}|{city.province_fa}"}]
            for city in found
        ]
        await self._adapter.send_message(
            chat_id,
            f"{_fa_num(len(found))} شهر پیدا شد — یکی را انتخاب کنید:",
            reply_markup={"inline_keyboard": keyboard},
        )

    async def _handle_callback(self, callback: dict[str, Any]) -> None:
        data = callback.get("data")
        message = callback.get("message") or {}
        chat_id = (message.get("chat") or {}).get("id")
        query_id = str(callback.get("id") or "")
        notice: str | None = None
        try:
            if not isinstance(data, str) or not data.startswith("city:"):
                notice = "درخواست ناشناخته"
                return
            name, _, province = data[len("city:") :].partition("|")
            try:
                city = self._cities.get_by_name(name, province or None)
                forecast = await self._forecast(city)
            except NasimError as error:
                notice = error.user_message_fa
                return
            if chat_id is None:
                notice = "این پیام دیگر در دسترس نیست؛ دوباره جست‌وجو کنید."
                return
            text = format_current_fa(city, forecast)
            if message.get("message_id") is not None and message.get("text"):
                try:
                    await self._adapter.edit_message_text(chat_id, message["message_id"], text)
                except BotApiError as error:
                    # Tapping the same city twice yields an unchanged message.
                    if "not modified" not in error.description_fa:
                        raise
            else:
                await self._adapter.send_message(chat_id, text)
        finally:
            # Always clear the button's loading state; never mask the original error.
            if query_id:
                with contextlib.suppress(BotApiError):
                    await self._adapter.answer_callback_query(query_id, notice)

    def _about_text(self) -> str:
        from nasim_tgbot._version import __version__

        return (
            "نسیم — آب‌وهوای فارسی، بدون تعارف.\n\n"
            "همین داده‌ها و همین قالب‌بندی که اپ و API می‌دهند، همین‌جا در چت "
            "می‌رسد؛ یک منبع حقیقت، چند سطح.\n\n"
            f"نسخه‌ی بات: {__version__}\n"
            "داده: Open-Meteo (برآورد مدل) · شهرها: GeoNames · کد: MIT"
        )

    async def _send(self, chat_id: int | str, text: str) -> None:
        await self._adapter.send_message(chat_id, text)
