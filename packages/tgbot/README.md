# nasim-tgbot

The NASIM messenger bot — Persian weather inside chats (v1.9.0).

- **Webhook**: `POST /bot/webhook/<secret>` mounted onto the NASIM API
  app when `NASIM_TG_BOT_TOKEN` + `NASIM_TG_WEBHOOK_SECRET` are set;
  guarded by Telegram's `X-Telegram-Bot-Api-Secret-Token` header AND
  the secret path segment (both constant-time compared).
- **Telegram Mini App**: `GET /bot/miniapp` — weather inside
  Telegram's webview; `initData` verified with the official
  HMAC-SHA256 `WebAppData` scheme before any user data is trusted.
- **Telegram-compatible messengers**: point `NASIM_TG_BOT_API_BASE`
  at the messenger's Bot API base and the same bot works there — we
  do not hardcode endpoints for APIs we have not read.

Commands (same data and same Persian formatting as the PWA):
`/weather شهر` · `/brief شهر` · `/cities جست‌وجو` · `/about` · `/help`

Set the webhook: `python -m nasim_tgbot.cli set-webhook https://your-host/bot/webhook/SECRET`

```bash
uv sync
uv run pytest packages/tgbot/tests -q
```
