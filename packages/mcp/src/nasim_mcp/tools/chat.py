"""«چت با نسیم» tool — the same honest engine the API serves.

The provider and quota come from the NASIM_CHAT_* environment: no key
configured means the tool answers with an honest Persian note instead
of pretending. The daily quota (10 per identity) is shared in-process
with any other chat surface of this server, and the global budget
still guards the free tier.
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING, Annotated, Any

from pydantic import Field

from nasim.chat import ChatContext, ChatEngine, DailyQuota, build_chat_provider
from nasim.errors import ChatDisabledError, ChatQuotaError, NasimError, ProviderError

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

from nasim_mcp.context import air_quality_provider, city_repository, weather_provider

_engine: ChatEngine | None = None


def _chat_engine() -> ChatEngine:
    global _engine
    if _engine is None:
        provider_name = os.environ.get("NASIM_CHAT_PROVIDER", "gemini")
        api_key = os.environ.get("NASIM_CHAT_API_KEY")
        model = os.environ.get("NASIM_CHAT_MODEL") or None
        provider = (
            build_chat_provider(provider_name, api_key, model)
            if (api_key or provider_name == "echo")
            else None
        )
        _engine = ChatEngine(
            provider,
            DailyQuota(
                per_identity=int(os.environ.get("NASIM_CHAT_DAILY_QUOTA", "10")),
                global_budget=int(os.environ.get("NASIM_CHAT_DAILY_BUDGET", "200")),
            ),
        )
    return _engine


def _context_for(city: str | None) -> ChatContext | None:
    if not city:
        return None
    target = city_repository().get_by_name(city)
    try:
        forecast = weather_provider().get_forecast(target.lat, target.lon, 1)
        current = forecast.current
    except ProviderError:
        current = None
    try:
        quality = air_quality_provider().get_air_quality(target.lat, target.lon)
        aqi_value = quality.aqi_us
        aqi_label_fa = quality.category.label_fa if quality.category else None
    except ProviderError:
        aqi_value = aqi_label_fa = None
    return ChatContext(
        city_label_fa=target.name_fa,
        condition_fa=current.condition.label_fa if current else None,
        temp_c=current.temperature_c if current else None,
        aqi_value=aqi_value,
        aqi_label_fa=aqi_label_fa,
    )


def _chat(message: str, city: str | None) -> dict[str, Any]:
    engine = _chat_engine()
    try:
        reply = engine.reply(message, identity="mcp-client", context=_context_for(city))
    except ChatQuotaError as error:
        return {"سهمیه": error.user_message_fa, "بازنشانی": error.reset_hint_fa}
    except ChatDisabledError as error:
        return {"چت": error.user_message_fa}
    except NasimError as error:
        return {"خطا": error.user_message_fa}
    return {
        "پاسخ": reply.reply_fa,
        "فراهم‌کننده": reply.provider,
        "مدل": reply.model,
        "پیام‌های_باقی‌مانده_امروز": reply.remaining_today,
    }


def register(server: MCPServer) -> None:
    @server.tool(
        name="chat_with_nasim",
        description=(
            "گفت‌وگوی کوتاه فارسی با «نسیم» درباره‌ی آب‌وهوا، کیفیت هوا، تصمیم‌های "
            "روزمره یا حافظ؛ پاسخ با زمینه‌ی هوای واقعی همین سرویس. سهمیه‌ی روزانه "
            "دارد (پیش‌فرض ۱۰ پیام در روز) و برای اعلان‌های بی‌ربط طراحی نشده است."
        ),
    )
    def chat_with_nasim(
        message: Annotated[str, Field(description="سؤال فارسی (حداکثر ۴۰۰ نویسه)")],
        city: Annotated[str | None, Field(description="شهر برای زمینه‌ی هوای واقعی")] = None,
    ) -> dict[str, Any]:
        return _chat(message, city)
