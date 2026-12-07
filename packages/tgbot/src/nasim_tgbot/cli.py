"""Operator CLI for the bot — set the webhook from the shell.

    nasim-tgbot set-webhook https://host/bot/webhook/SECRET
    python -m nasim_tgbot.cli set-webhook https://host/bot/webhook/SECRET

Reads ``NASIM_TG_BOT_TOKEN``, ``NASIM_TG_WEBHOOK_SECRET`` and
``NASIM_TG_BOT_API_BASE`` from the environment (same config as the
server — one source of truth); flags override.
"""

from __future__ import annotations

import argparse
import asyncio
import io
import os
import sys

from nasim_tgbot.adapters import BotApiAdapter


def _utf8_stdio() -> None:
    """Write Persian output as UTF-8 whatever the console code page is.

    On Windows, a redirected or piped stdout defaults to the ANSI code
    page (cp1252 on most CI runners), which cannot encode Persian and
    crashes ``print`` with ``UnicodeEncodeError``.
    """
    for stream in (sys.stdout, sys.stderr):
        if (
            isinstance(stream, io.TextIOWrapper)
            and stream.encoding.replace("-", "").lower() != "utf8"
        ):
            stream.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    parser = argparse.ArgumentParser(
        prog="nasim-tgbot",
        description="ابزار اپراتور بات نسیم — تنظیم وب‌هوک",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    hook = sub.add_parser("set-webhook", help="ثبت نشانی وب‌هوک نزد Bot API")
    hook.add_argument("url", help="مثلاً https://host/bot/webhook/SECRET")
    hook.add_argument("--token", default=None, help="پیش‌فرض: NASIM_TG_BOT_TOKEN")
    hook.add_argument("--secret", default=None, help="پیش‌فرض: NASIM_TG_WEBHOOK_SECRET")
    hook.add_argument("--base", default=None, help="پیش‌فرض: NASIM_TG_BOT_API_BASE")

    args = parser.parse_args(argv)
    token = args.token or os.environ.get("NASIM_TG_BOT_TOKEN", "")
    secret = args.secret or os.environ.get("NASIM_TG_WEBHOOK_SECRET", "")
    base = args.base or os.environ.get("NASIM_TG_BOT_API_BASE", "https://api.telegram.org")
    if not token or not secret:
        print("✗ توکن بات و رمز وب‌هوک لازم است (NASIM_TG_BOT_TOKEN / NASIM_TG_WEBHOOK_SECRET).")
        return 2

    async def _run() -> None:
        adapter = BotApiAdapter(base_url=base, token=token)
        me = await adapter.get_me()
        await adapter.set_webhook(args.url, secret)
        print(f"✓ وب‌هوک برای @{me.get('username', '?')} ثبت شد.")

    try:
        asyncio.run(_run())
    except Exception as error:
        print(f"✗ ثبت وب‌هوک ناموفق بود: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
