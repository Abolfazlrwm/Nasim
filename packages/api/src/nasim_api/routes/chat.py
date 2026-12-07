"""«چت با نسیم» — POST /v1/chat, the service's first (and only) POST.

The chat is honest by construction: the Persian system prompt forbids
inventing weather numbers, the context block carries REAL provider data
(resolved live; upstream failure degrades to a general answer instead
of a fake reading), the quota (10 messages per identity per Tehran day)
is spent before any upstream call, and every error is a Persian body.

Privacy boundary: the user's message and the small context block are
sent to the configured external LLM provider — nothing is stored, but
the request does leave this server. Docs and PRIVACY.md say so.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from nasim.aqi import AirQualityProvider
from nasim.chat import ChatContext, ChatEngine, ChatTurn, StreamedReply
from nasim.cities.directory import by_admin_id
from nasim.cities.repository import CityRepository
from nasim.errors import ChatDisabledError, ChatQuotaError, NasimError, ProviderError
from nasim.weather.base import WeatherProvider
from nasim_api.deps import air_quality_provider, chat_engine, city_repository, weather_provider
from nasim_api.hardening import client_ip

TEHRAN = ZoneInfo("Asia/Tehran")

router = APIRouter(tags=["chat"])

MAX_HISTORY_ITEMS = 8


class ChatTurnIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=400)


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=800,
        description="سؤال فارسی (پردازش‌گر سقف ۴۰۰ نویسه را اعمال می‌کند)",
    )
    city: Annotated[str | None, Field(description="شهر برای زمینه‌ی هوای واقعی")] = None
    province: Annotated[str | None, Field(description="برای رفع ابهام شهرهای هم‌نام")] = None
    directory_id: int | None = Field(
        default=None, ge=1, description="شناسهٔ شهر در فهرست تقسیمات ۱۴۰۴"
    )
    history: Annotated[
        list[ChatTurnIn] | None,
        Field(description="چند پیام آخر گفت‌وگو (حداکثر ۸؛ هیچ‌جا ذخیره نمی‌شود)"),
    ] = None


class ChatResponse(BaseModel):
    reply_fa: str
    provider: str
    model: str
    remaining_today: int


def _seconds_until_tehran_midnight() -> int:
    now = datetime.now(TEHRAN)
    next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1, int((next_midnight - now).total_seconds()))


def _engine_errors_as_http(call):
    """Run the engine gate and map its errors to Persian JSON responses."""
    try:
        return call()
    except ChatQuotaError as error:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "chat_quota_exhausted",
                "message_fa": error.user_message_fa,
                "hint_fa": error.reset_hint_fa,
            },
            headers={"Retry-After": str(_seconds_until_tehran_midnight())},
        ) from error
    except ChatDisabledError as error:
        raise HTTPException(
            status_code=503,
            detail={"code": "chat_disabled", "message_fa": error.user_message_fa},
        ) from error
    except NasimError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "chat_invalid_message", "message_fa": error.user_message_fa},
        ) from error


def _build_context(
    city_repo: CityRepository,
    weather,
    air,
    city: str | None,
    province: str | None,
    directory_id: int | None = None,
) -> ChatContext | None:
    if directory_id is not None:
        entry = by_admin_id().get(directory_id)
        if entry is None:
            raise HTTPException(
                status_code=404, detail={"code": "unknown_city", "message_fa": "شهر یافت نشد."}
            )
        label = f"{entry.name_fa}، {entry.province_fa}"
        if entry.lat is None or entry.lon is None:
            return ChatContext(city_label_fa=label)
        lat, lon = entry.lat, entry.lon
    elif city:
        target = city_repo.get_by_name(city, province)
        lat, lon, label = target.lat, target.lon, target.name_fa
    else:
        return None
    try:
        forecast = weather.get_forecast(lat, lon, 1)
        current = forecast.current
        condition_fa = current.condition.label_fa
        temp_c = current.temperature_c
    except ProviderError:
        # keep chatting — honestly, without fake weather numbers
        condition_fa = temp_c = None
    try:
        quality = air.get_air_quality(lat, lon)
        aqi_value = quality.aqi_us
        aqi_label_fa = quality.category.label_fa if quality.category else None
    except ProviderError:
        aqi_value = aqi_label_fa = None
    return ChatContext(
        city_label_fa=label,
        condition_fa=condition_fa,
        temp_c=temp_c,
        aqi_value=aqi_value,
        aqi_label_fa=aqi_label_fa,
    )


@router.get("/v1/chat", include_in_schema=False)
def chat_method_not_allowed() -> None:
    """GET is not the chat method — answer deterministically in Persian."""
    raise HTTPException(
        status_code=405,
        detail={"code": "method_not_allowed", "message_fa": "چت فقط با POST کار می‌کند."},
    )


@router.post(
    "/v1/chat",
    operation_id="v1_chat",
    response_model=ChatResponse,
    summary="چت با نسیم (سهمیه‌ی ۱۰ پیام در روز)",
    description=(
        "دستیار فارسی‌زبان آب‌وهوا، کیفیت هوا، تصمیم‌ها و حافظ — با زمینه‌ی هوای "
        "واقعی از همین سرویس. سهمیه: ۱۰ پیام در روز برای هر کلاینت (نیمه‌شب تهران)، "
        "به‌علاوه سقف کل روزانه برای حفظ سطح رایگان سرویس هوش مصنوعی.\n\n"
        "**حریم خصوصی**: پیام شما به سرویس هوش مصنوعی خارجیِ پیکربندی‌شده ارسال "
        "می‌شود؛ هیچ گفت‌وگویی ذخیره نمی‌شود."
    ),
)
def chat(
    request: Request,
    payload: ChatRequest,
    engine: Annotated[ChatEngine, Depends(chat_engine)],
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
) -> ChatResponse:
    identity = client_ip(request, trust_proxy=request.app.state.settings.trust_proxy)
    context = _build_context(
        city_repo, weather, air, payload.city, payload.province, payload.directory_id
    )
    history = [
        ChatTurn(role=turn.role, content=turn.content)
        for turn in (payload.history or [])[-MAX_HISTORY_ITEMS:]
    ]
    reply = _engine_errors_as_http(
        lambda: engine.reply(
            payload.message,
            identity=identity,
            context=context,
            history=history,
        )
    )

    # JSONResponse so the honest counter also rides the headers
    return JSONResponse(
        status_code=200,
        content={
            "reply_fa": reply.reply_fa,
            "provider": reply.provider,
            "model": reply.model,
            "remaining_today": reply.remaining_today,
        },
        headers={"X-Chat-Remaining": str(reply.remaining_today)},
    )


class ChatQuotaResponse(BaseModel):
    """The honest quota snapshot for the calling client (peek, no spend)."""

    remaining_today: int
    daily_quota: int


@router.get(
    "/v1/chat/quota",
    operation_id="v1_chat_quota",
    summary="سهمیه‌ی چت من (بدون هزینه)",
    description=(
        "چند پیام برای این کلاینت در روز جلالیِ تهران باقی مانده است. "
        "شمارنده در فرآیند سرور است (همان دامنه‌ی صداقت rate limiter): "
        "ریستارت سرور آن را صفر می‌کند و در استقرار چندنمونه‌ای هر نمونه "
        "شمارش خودش را دارد — محافظ سخت، سقف کل روزانه است."
    ),
)
def chat_quota(
    request: Request,
    engine: Annotated[ChatEngine, Depends(chat_engine)],
) -> ChatQuotaResponse:
    if engine.provider is None:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "chat_disabled",
                "message_fa": (
                    "چت هوشمند فعال نیست؛ مدیر سرور باید کلید ارائه‌دهنده "
                    "یا یک مدل محلی نصب‌شده را تنظیم کند."
                ),
            },
        )
    identity = client_ip(request, trust_proxy=request.app.state.settings.trust_proxy)
    return ChatQuotaResponse(
        remaining_today=engine.quota.peek(identity),
        daily_quota=engine.quota.per_identity,
    )


def _sse(event: str, payload: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _stream_events(streamed: StreamedReply) -> Iterator[str]:
    """SSE contract (ADR 0018): meta → delta… → error? → done.

    The meta block is final (the quota is already spent); a provider
    failure mid-stream becomes an honest ``error`` event after any
    partial text, then ``done`` — never a fake clean finish.
    """
    yield _sse(
        "meta",
        {
            "provider": streamed.provider,
            "model": streamed.model,
            "remaining_today": streamed.remaining_today,
        },
    )
    try:
        for delta in streamed.chunks:
            if delta:
                yield _sse("delta", {"text": delta})
    except ProviderError:
        yield _sse(
            "error",
            {"message_fa": "پاسخ نیمه‌کاره ماند؛ سرویس هوش مصنوعی قطع شد. بعداً دوباره تلاش کنید."},
        )
    yield _sse("done", {})


@router.post(
    "/v1/chat/stream",
    operation_id="v1_chat_stream",
    response_model=None,
    summary="چت با نسیم — پاسخ جریانی (SSE)",
    description=(
        "همان `POST /v1/chat` با پاسخ Server-Sent Events: اول `event: meta` "
        "(فراهم‌کننده، مدل، پیام‌های باقی‌مانده) سپس `event: delta` برای هر "
        "قطعه‌ی متن، در صورت خطای میانه یک `event: error` صادقانه و در پایان "
        "`event: done`. سهمیه همان ۱۰ پیام در روز است و قبل از جریان خرج می‌شود. "
        "**حریم خصوصی**: مانند /v1/chat — پیام به سرویس هوش مصنوعی خارجی می‌رود."
    ),
)
def chat_stream(
    request: Request,
    payload: ChatRequest,
    engine: Annotated[ChatEngine, Depends(chat_engine)],
    city_repo: Annotated[CityRepository, Depends(city_repository)],
    weather: Annotated[WeatherProvider, Depends(weather_provider)],
    air: Annotated[AirQualityProvider, Depends(air_quality_provider)],
) -> StreamingResponse:
    identity = client_ip(request, trust_proxy=request.app.state.settings.trust_proxy)
    context = _build_context(
        city_repo, weather, air, payload.city, payload.province, payload.directory_id
    )
    history = [
        ChatTurn(role=turn.role, content=turn.content)
        for turn in (payload.history or [])[-MAX_HISTORY_ITEMS:]
    ]
    # eager call: validation + quota run NOW (errors stay JSON), only the
    # provider stream stays lazy
    streamed = _engine_errors_as_http(
        lambda: engine.reply_stream(
            payload.message,
            identity=identity,
            context=context,
            history=history,
        )
    )
    return StreamingResponse(
        _stream_events(streamed),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Chat-Remaining": str(streamed.remaining_today),
        },
    )
