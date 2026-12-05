"""CLI honesty — missing config is exit 2, never a network call."""

from __future__ import annotations

from nasim_tgbot.cli import main


def test_missing_token_is_usage_error(monkeypatch) -> None:
    monkeypatch.delenv("NASIM_TG_BOT_TOKEN", raising=False)
    monkeypatch.delenv("NASIM_TG_WEBHOOK_SECRET", raising=False)
    assert main(["set-webhook", "https://host/bot/webhook/x"]) == 2
