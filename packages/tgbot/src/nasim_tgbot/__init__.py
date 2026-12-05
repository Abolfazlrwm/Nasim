"""NASIM messenger bot — Persian weather inside chats (v1.9.0, «همه‌جا»).

One command surface, two transports:

- **Webhook**: ``POST /bot/webhook/<secret>`` mounted onto the NASIM
  API app (guarded by Telegram's ``X-Telegram-Bot-Api-Secret-Token``
  header AND the secret in the path — both compared in constant time).
- **Telegram Mini App**: ``GET /bot/miniapp`` — the weather card inside
  Telegram's own webview, with ``initData`` verified by the official
  HMAC-SHA256 ``WebAppData`` scheme before any user data is trusted.

The bot core is transport-agnostic: any messenger that ships a
Telegram-compatible Bot API (Bale-style forks) works by pointing
``NASIM_TG_BOT_API_BASE`` at it — we do not invent endpoints for
messengers we have not read the docs of.
"""

from nasim_tgbot._version import __version__

__all__ = ["__version__"]
