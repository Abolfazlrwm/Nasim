"""App factory: config, hardening, error handlers, routers, PWA and docs.

``build_app`` is pure composition — tests inject :class:`Settings` and
fake providers (through FastAPI's ``dependency_overrides``); production
uses the Open-Meteo singletons from :mod:`nasim_api.deps` and the env
via :class:`nasim_api.config.Settings`.
"""

from __future__ import annotations

import logging
import mimetypes
import os
import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

import nasim_api
from nasim_api.config import Settings
from nasim_api.errors import register_exception_handlers
from nasim_api.hardening import (
    WEBHOOK_ACCESS_FILTER,
    BodySizeLimitMiddleware,
    build_limiter,
    install_security_headers,
    request_context,
)
from nasim_api.routes import register_routes

_DESCRIPTION = """NASIM (نسیم) HTTP API + PWA — Persian weather, air quality & Hafez.

فارسی‌محور: توضیح‌ها فارسی، مقادیر فارسی، خطاها با پیام فارسی و برچسب‌های صداقت
(«برآورد مدل، نه ایستگاه زمینی»).

**داده‌ها**: شهرها (GeoNames، CC BY 4.0) · آب‌وهوا و کیفیت هوا (Open-Meteo، رایگان و بدون کلید) ·
شعر حافظ (متن‌های مالکیت عموم). مجوز کد: MIT.

سرویس شامل محافظت‌های production است: rate limiting (درخواست‌های هر کلاینت با
``Retry-After``)، شناسه‌ی درخواست (``X-Request-ID``) در لاگ‌ها و پیام‌های خطا،
GZip و هدرهای امنیتی. پیکربندی با متغیرهای محیطی ``NASIM_``.
"""


def _configure_logging(settings: Settings) -> None:
    logging.getLogger("uvicorn.access").addFilter(WEBHOOK_ACCESS_FILTER)
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def _bot_providers() -> dict[str, object]:
    """The app's own singletons, handed to the bot — one data path."""
    from nasim_api import deps

    return {
        "cities": deps.city_repository(),
        "weather": deps.weather_provider(),
        "air": deps.air_quality_provider(),
        "poetry": deps.poetry_repository(),
    }


def _attach_bot(app: FastAPI, settings: Settings) -> None:
    """Mount the messenger bot when nasim-tgbot is installed.

    The router itself owns the honesty: unconfigured ⇒ /bot/* answers
    the same shaped 404 every disabled NASIM route gives. Absent
    package ⇒ the routes do not exist at all (static 405/404).
    """
    try:
        from nasim_tgbot.integration import attach_bot
    except ImportError:
        if settings.tg_bot_token:
            logging.getLogger("nasim_api").warning(
                "tg_bot_token تنظیم شده اما بسته‌ی nasim-tgbot نصب نیست — بات غیرفعال ماند."
            )
        return
    attach_bot(app, settings, providers=_bot_providers)


def build_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app from :class:`Settings` (or the environment)."""
    settings = settings or Settings()
    _configure_logging(settings)
    frontend_dir = settings.resolved_frontend_dir()

    app = FastAPI(
        title="NASIM API",
        version=nasim_api.__version__,
        description=_DESCRIPTION,
        contact={
            "name": "Abolfazl Ranjbaran",
            "url": "https://github.com/Abolfazlrwm/Nasim",
        },
        license_info={
            "name": "MIT",
            "url": "https://github.com/Abolfazlrwm/Nasim/blob/main/LICENSE",
        },
        terms_of_service="https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md",
        openapi_tags=[
            {"name": "meta", "description": "اطلاعات سرویس و سلامت"},
            {"name": "cities", "description": "جست‌وجوی فازی و دریافت شهرها"},
            {"name": "weather", "description": "وضعیت فعلی و پیش‌بینی (Open-Meteo)"},
            {"name": "air-quality", "description": "شاخص AQI آمریکا و توصیه‌ی گروه‌محور"},
            {
                "name": "alerts",
                "description": "هشدارهای فعال: گرما، سرما، باد، UV، بارش، رعدوبرق و کیفیت هوا",
            },
            {"name": "decisions", "description": "should_i، what_to_wear و مقایسه‌ی شهرها"},
            {"name": "daily-brief", "description": "کارت صبحگاهی مرکب"},
            {"name": "poetry", "description": "فال حافظ، جست‌وجو و شعر روز"},
        ],
    )
    app.state.environment = settings.environment
    app.state.settings = settings
    app.state.started_at = time.monotonic()

    # Innermost: the 413 still passes through request IDs, logs and headers.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_request_body_bytes)
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        # Cross-origin chat is opt-in; the wildcard default remains read-only.
        allow_methods=["GET", "OPTIONS"]
        if "*" in settings.cors_origins
        else ["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    register_routes(app, card_at_root=frontend_dir is None)
    _attach_bot(app, settings)
    install_security_headers(app)
    app.state.limiter = build_limiter(settings)
    request_context(app, settings, app.state.limiter)

    if frontend_dir is not None:
        # Windows registry MIME tables do not always include bundled web fonts.
        mimetypes.add_type("font/woff2", ".woff2")
        # Mounted last: it only receives paths no router claimed. The
        # service card is reachable at /about.
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="pwa")

    return app


DEFAULT_HOST = "127.0.0.1"


def main() -> None:
    """Console-script entry point: run uvicorn with env-driven host/port.

    The default bind address is loopback, like uvicorn's own: a plain
    ``pip install nasim-api && nasim-api`` must not publish the service,
    and the quota of any configured chat key, to the whole network.
    Deployments opt in with ``NASIM_HOST=0.0.0.0``, as the container
    image does.
    """
    import uvicorn

    uvicorn.run(
        "nasim_api.app:app",
        host=os.getenv("NASIM_HOST", DEFAULT_HOST),
        port=int(os.getenv("NASIM_PORT", "8000")),
    )
