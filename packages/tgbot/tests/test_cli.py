"""CLI honesty — missing config is exit 2, never a network call."""

from __future__ import annotations

import io
import sys

import pytest
from nasim_tgbot.cli import main


def test_missing_token_is_usage_error(monkeypatch) -> None:
    monkeypatch.delenv("NASIM_TG_BOT_TOKEN", raising=False)
    monkeypatch.delenv("NASIM_TG_WEBHOOK_SECRET", raising=False)
    assert main(["set-webhook", "https://host/bot/webhook/x"]) == 2


def test_persian_help_survives_a_windows_code_page(monkeypatch: pytest.MonkeyPatch) -> None:
    # A piped stdout on Windows is cp1252; the Persian help text used to
    # crash with UnicodeEncodeError (found by the clean-install CI job).
    buffer = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(buffer, encoding="cp1252"))
    with pytest.raises(SystemExit) as exit_info:
        main(["--help"])
    sys.stdout.flush()
    assert exit_info.value.code == 0
    assert "ابزار اپراتور بات نسیم" in buffer.getvalue().decode("utf-8")
