# nasim-tgbot

**The messenger bot and Telegram Mini App of
[NASIM (نسیم)](https://abolfazlrwm.github.io/Nasim/)** — Persian weather,
daily briefs and city search inside chats. It works with Telegram and with
any messenger that offers a Telegram-compatible Bot API.

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-bot%20guide-0f766e)](https://abolfazlrwm.github.io/Nasim/everywhere/)
[![PyPI](https://img.shields.io/pypi/v/nasim-tgbot)](https://pypi.org/project/nasim-tgbot/)
[![Python versions](https://img.shields.io/pypi/pyversions/nasim-tgbot)](https://pypi.org/project/nasim-tgbot/)

## What it does

| Command | Reply |
| --- | --- |
| `/weather شهر` | Current conditions and today's forecast for a city |
| `/brief شهر` | The composed daily brief: weather, air quality, advice and a poem |
| `/cities جست‌وجو` | Fuzzy Persian city search |
| `/about`, `/help`, `/start` | About the service and how to use it |

The **Mini App** at `/bot/miniapp` shows the same weather card inside
Telegram's own web view.

## Install

The bot mounts onto the NASIM API, so install it through the API's extra:

```bash
pip install "nasim-api[bot]"
```

Python 3.11 or newer. `nasim-tgbot` never imports `nasim-api`; the API calls
its integration hook and hands over its own data providers, so the bot,
the web app and the API answer from one data path.

## Configure and run

```bash
export NASIM_TG_BOT_TOKEN="123456:token-from-BotFather"
export NASIM_TG_WEBHOOK_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
NASIM_HOST=0.0.0.0 nasim-api

# once, from any shell with the same variables:
nasim-tgbot set-webhook "https://your-host/bot/webhook/$NASIM_TG_WEBHOOK_SECRET"
```

| Variable | Purpose |
| --- | --- |
| `NASIM_TG_BOT_TOKEN` | Bot token; enables the Mini App and, with the secret, the webhook |
| `NASIM_TG_WEBHOOK_SECRET` | Shared secret for the webhook path and header |
| `NASIM_TG_BOT_API_BASE` | Bot API base for Telegram-compatible messengers (default `https://api.telegram.org`) |

## Security

- **Two locks on the webhook.** `POST /bot/webhook/{secret}` requires the
  secret path segment **and** Telegram's `X-Telegram-Bot-Api-Secret-Token`
  header; both are compared in constant time, and the secret is redacted
  from access logs.
- **Verified Mini App sessions.** `initData` is checked with Telegram's
  HMAC-SHA256 `WebAppData` scheme and rejected when older than 24 hours,
  before any user data is trusted. The sign-in endpoint is rate limited.
- **Honest when off.** Without a token and secret, every bot route answers
  the same structured 404 as any disabled NASIM feature.
- **No invented endpoints.** Other messengers work only through their own
  Telegram-compatible Bot API base URL.

## Links

- Bot and Mini App guide (Persian): <https://abolfazlrwm.github.io/Nasim/everywhere/>
- Source and issues: <https://github.com/Abolfazlrwm/Nasim>
- Changelog: <https://github.com/Abolfazlrwm/Nasim/blob/main/CHANGELOG.md>

Licensed under MIT.
