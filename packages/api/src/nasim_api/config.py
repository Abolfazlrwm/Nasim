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
        description="Honor the first X-Forwarded-For hop as the client IP",
    )
    frontend_dir: str | None = Field(
        default_factory=_default_frontend_dir,
        description="Directory of the PWA static files; empty string disables",
    )
    log_level: str = Field(default="INFO", description="Logging level name")

    def resolved_frontend_dir(self) -> Path | None:
        """The effective PWA directory, or ``None`` in headless mode."""
        if not self.frontend_dir or not self.frontend_dir.strip():
            return None
        path = Path(self.frontend_dir)
        return path if path.is_dir() else None
