"""Bot API adapter — one client for every Telegram-compatible messenger.

Telegram, and the messengers that forked its Bot API (Bale-style),
all expose ``POST {base}/bot{token}/{method}`` returning
``{"ok": true, "result": …}``. The adapter speaks exactly that shape;
the base URL comes from settings, so supporting a new compatible
messenger is an env var — not a code change. Endpoints we have not
read documentation for are deliberately NOT hardcoded.
"""

from __future__ import annotations

import logging
from typing import Any, cast

import httpx


class _SkipBotRequestURLs(logging.Filter):
    """HTTPX request URLs contain the Bot API credential in their path."""

    def filter(self, record: logging.LogRecord) -> bool:
        return not (
            isinstance(record.args, tuple)
            and any(isinstance(arg, httpx.URL) and "/bot" in arg.path for arg in record.args)
        )


_SKIP_BOT_URLS = _SkipBotRequestURLs()


class BotApiError(Exception):
    """The Bot API answered ``ok: false`` (or the transport failed)."""

    def __init__(self, method: str, description_fa: str) -> None:
        super().__init__(description_fa)
        self.method = method
        self.description_fa = description_fa


class BotApiAdapter:
    """Async client for a Telegram-compatible Bot API deployment."""

    def __init__(
        self,
        base_url: str,
        token: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        logging.getLogger("httpx").addFilter(_SKIP_BOT_URLS)
        self._base = base_url.rstrip("/")
        self._token = token
        self._client = client or httpx.AsyncClient(timeout=15.0)

    async def call(self, method: str, payload: dict[str, Any] | None = None) -> Any:
        try:
            response = await self._client.post(
                f"{self._base}/bot{self._token}/{method}",
                json=payload or {},
            )
        except httpx.HTTPError:
            # Transport errors can embed the request URL, which contains the token.
            raise BotApiError(method, "پاسخ معتبر از Bot API دریافت نشد") from None
        try:
            data = response.json()
        except ValueError:
            data = None
        if response.is_error or not isinstance(data, dict) or not data.get("ok"):
            # Bot API descriptions explain the refusal (e.g. "message is not
            # modified") and never echo the token; bound them for logs.
            description = data.get("description") if isinstance(data, dict) else None
            detail = str(description)[:200] if description else f"HTTP {response.status_code}"
            raise BotApiError(method, f"تماس Bot API ناموفق بود: {detail}")
        return data.get("result")

    async def get_me(self) -> dict[str, Any]:
        return cast("dict[str, Any]", await self.call("getMe"))

    async def send_message(
        self,
        chat_id: int | str,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        return cast("dict[str, Any]", await self.call("sendMessage", payload))

    async def edit_message_text(
        self, chat_id: int | str, message_id: int, text: str
    ) -> dict[str, Any]:
        return cast(
            "dict[str, Any]",
            await self.call(
                "editMessageText",
                {"chat_id": chat_id, "message_id": message_id, "text": text},
            ),
        )

    async def answer_callback_query(self, callback_query_id: str, text: str | None = None) -> Any:
        payload: dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        return await self.call("answerCallbackQuery", payload)

    async def set_webhook(self, url: str, secret_token: str) -> Any:
        return await self.call(
            "setWebhook",
            {
                "url": url,
                "secret_token": secret_token,
                "allowed_updates": ["message", "callback_query"],
            },
        )
