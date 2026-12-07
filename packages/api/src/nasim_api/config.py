"""Typed configuration for the NASIM API service.

Everything comes from environment variables (``NASIM_`` prefix) so the
same image runs in dev and production. Constructing :class:`Settings`
directly is also supported — that is how tests pin behaviours.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_PACKAGE_DIR = Path(__file__).resolve().parent


def _default_frontend_dir() -> str:
    """The PWA assets shipped inside the package (same in wheel and repo)."""
    return str(_PACKAGE_DIR / "frontend")


class Settings(BaseSettings):
    """Runtime configuration (env prefix ``NASIM_``, e.g. ``NASIM_PORT``)."""

    model_config = SettingsConfigDict(
        env_prefix="NASIM_",
        env_file=".env",
        extra="ignore",
    )

    environment: str = Field(
        default="dev",
        description="'dev' (human logs) or 'prod' (JSON logs)",
    )
    cors_origins: list[str] = Field(
        default_factory=lambda: ["*"],
        description="Comma-separated allowed origins; '*' allows any",
    )
    # Rate limiting: 0 disables the limiter entirely.
    rate_limit_max: int = Field(
        default=120,
        ge=0,
        description="Max requests per client per window (0 = unlimited)",
    )
    rate_limit_window_s: float = Field(
        default=60.0,
        gt=0,
        description="Rate-limit window in seconds",
    )
    trust_proxy: bool = Field(
        default=False,
        description="Identify clients from X-Forwarded-For entries added by trusted proxies",
    )
    trusted_proxy_hops: int = Field(
        default=1,
        ge=1,
        le=10,
        description="Number of trusted reverse proxies that append to X-Forwarded-For",
    )
    max_request_body_bytes: int = Field(
        default=262_144,
        ge=0,
        description="Largest accepted request body in bytes (0 disables the limit)",
    )
    frontend_dir: str | None = Field(
        default_factory=_default_frontend_dir,
        description="Directory of the PWA static files; empty string disables",
    )
    log_level: str = Field(default="INFO", description="Logging level name")

    # Chat («چت با نسیم», v1.3.0): a free-tier LLM behind POST /v1/chat.
    # The provider key stays on the server; quotas are in-process (the
    # same honesty scope as the rate limiter) and the global daily
    # budget protects the free tier from one identity eating it all.
    chat_provider: str = Field(
        default="gemini",
        description="'gemini' | 'openrouter' | 'ollama' | 'echo' (test double)",
    )
    chat_api_key: str | None = Field(
        default=None, description="Provider key; chat answers 503 without one"
    )
    chat_model: str | None = Field(
        default=None, description="Model id; provider default when unset"
    )
    chat_daily_quota: int = Field(
        default=10, ge=1, description="Messages per identity per Tehran day"
    )
    chat_daily_budget: int = Field(
        default=200, ge=1, description="Global messages per day (free-tier guard)"
    )

    # Shared counters (v1.6.0): unset ⇒ in-process stores (unchanged).
    # Set to a SQLite path ⇒ the rate limiter and the chat quota share
    # one file across uvicorn workers on this host. Single-host only.
    shared_state_db: str | None = Field(
        default=None,
        description="SQLite path for cross-worker counters; unset = in-process",
    )
    # Declared uvicorn worker count (v1.7.0): the dashboard cannot count
    # processes it cannot see — the operator declares, the dashboard
    # warns when declared>1 while counters are still in-process.
    workers: int = Field(
        default=1,
        ge=1,
        le=256,
        description="Declared uvicorn worker count (dashboard visibility)",
    )
    # Messenger bot (v1.9.0): token+secret enable the webhook and the
    # Mini App; the base URL swaps in any Telegram-compatible Bot API
    # (Bale-style forks) — we never hardcode APIs we have not read.
    tg_bot_token: str | None = Field(
        default=None,
        description="Bot token from BotFather (or the messenger's equivalent)",
    )
    tg_webhook_secret: str | None = Field(
        default=None,
        description="Webhook secret: path segment AND header value, constant-time compared",
    )
    tg_bot_api_base: str = Field(
        default="https://api.telegram.org",
        description="Bot API base URL (Telegram-compatible messengers)",
    )
    tg_bot_username: str | None = Field(
        default=None,
        description="Bot display name, e.g. nasim_weather_bot",
    )

    # Operator dashboard (v1.5.0): GET /internal/stats + /internal/dashboard.
    # Unset ⇒ the endpoints answer 404 honestly; the token is compared with
    # secrets.compare_digest at the route layer.
    admin_token: str | None = Field(
        default=None,
        description="X-Admin-Token value for /internal/*; unset disables them",
    )

    def resolved_frontend_dir(self) -> Path | None:
        """The effective PWA directory, or ``None`` in headless mode."""
        if not self.frontend_dir or not self.frontend_dir.strip():
            return None
        path = Path(self.frontend_dir)
        return path if path.is_dir() else None
