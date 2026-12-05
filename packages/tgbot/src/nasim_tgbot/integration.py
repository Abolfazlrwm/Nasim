"""Mount the bot onto a FastAPI app — the api ↔ tgbot bridge.

``nasim_api.main.build_app`` calls :func:`attach_bot` when the bot is
configured; this package never imports ``nasim_api`` (no cycle). The
``providers`` callable is passed in by the api so the bot shares the
app's own singletons — one data path everywhere.

Honesty gates:
- unconfigured (no token or no secret) ⇒ 404 on every bot route;
- webhook requires BOTH the secret path segment and Telegram's
  ``X-Telegram-Bot-Api-Secret-Token`` header, constant-time compared.
"""

from __future__ import annotations

import secrets
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from nasim_tgbot.adapters import BotApiAdapter
from nasim_tgbot.bot import NasimBot
from nasim_tgbot.miniapp import MINIAPP_HTML, validate_init_data

if TYPE_CHECKING:
    from fastapi import FastAPI

ProvidersFn = Callable[[], dict[str, Any]]


def _make_adapter(settings: Any) -> BotApiAdapter:
    """Factory so tests can inject a recording adapter."""
    return BotApiAdapter(
        base_url=settings.tg_bot_api_base,
        token=settings.tg_bot_token or "",
    )


def attach_bot(app: FastAPI, settings: Any, providers: ProvidersFn) -> None:
    """Include the bot router; a no-op when unconfigured (stays honest 404)."""
    app.include_router(build_router(settings, providers))


def build_router(settings: Any, providers: ProvidersFn) -> APIRouter:
    router = APIRouter(prefix="/bot", tags=["bot"])

    configured = bool(settings.tg_bot_token and settings.tg_webhook_secret)
    miniapp_enabled = bool(settings.tg_bot_token)

    bot_holder: dict[str, NasimBot] = {}

    def _bot() -> NasimBot:
        if "bot" not in bot_holder:
            sources = providers()
            bot_holder["bot"] = NasimBot(
                adapter=_make_adapter(settings),
                cities=sources["cities"],
                weather=sources["weather"],
                air=sources["air"],
                poetry=sources["poetry"],
            )
        return bot_holder["bot"]

    @router.post(
        "/webhook/{secret}",
        operation_id="bot_webhook",
        include_in_schema=False,
    )
    async def webhook(secret: str, request: Request) -> JSONResponse:
        if not configured:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "bot_disabled",
                    "message_fa": "بات پیام‌رسان غیرفعال است؛ برای فعال‌سازی، "
                    "NASIM_TG_BOT_TOKEN و NASIM_TG_WEBHOOK_SECRET را تنظیم کنید.",
                },
            )
        # two locks on the same door: the path segment and the header
        if not secrets.compare_digest(secret, settings.tg_webhook_secret or ""):
            raise HTTPException(
                status_code=403,
                detail={"code": "bot_forbidden", "message_fa": "رمز وب‌هوک نامعتبر است."},
            )
        header = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not secrets.compare_digest(header, settings.tg_webhook_secret or ""):
            raise HTTPException(
                status_code=403,
                detail={"code": "bot_forbidden", "message_fa": "رمز وب‌هوک نامعتبر است."},
            )
        update = await request.json()
        await _bot().handle_update(update)
        return JSONResponse({"ok": True})

    @router.get(
        "/miniapp",
        operation_id="bot_miniapp",
        response_class=HTMLResponse,
        include_in_schema=False,
    )
    def miniapp() -> HTMLResponse:
        if not miniapp_enabled:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "miniapp_disabled",
                    "message_fa": "مینی‌اپ غیرفعال است؛ NASIM_TG_BOT_TOKEN لازم است.",
                },
            )
        return HTMLResponse(MINIAPP_HTML)

    @router.post(
        "/miniapp/auth",
        operation_id="bot_miniapp_auth",
        summary="اعتبارسنجی initData مینی‌اپ تلگرام",
        description=(
            "امضای HMAC بر اساس توکن بات بررسی می‌شود؛ کاربر فقط وقتی "
            "«تأییدشده» است که امضا و تاریخ سند معتبر باشند. پاسخ هیچ "
            "داده‌ای که تأیید نشده را برنمی‌گرداند."
        ),
    )
    async def miniapp_auth(request: Request) -> JSONResponse:
        if not miniapp_enabled:
            raise HTTPException(
                status_code=404,
                detail={"code": "miniapp_disabled", "message_fa": "مینی‌اپ غیرفعال است."},
            )
        body = await request.json()
        user = validate_init_data(
            body.get("init_data", ""),
            settings.tg_bot_token or "",
        )
        if user is None:
            return JSONResponse(
                {
                    "valid": False,
                    "message_fa": "امضای initData معتبر نیست — این درخواست از تلگرام نیامده است.",
                },
                status_code=401,
            )
        return JSONResponse({"valid": True, "user": user})

    return router
