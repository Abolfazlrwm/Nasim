"""Service metadata: the service card (Persian) and the health probe.

The card lives at ``/about`` when the PWA is mounted (``/`` serves the
app) and at ``/`` in headless (API-only) deployments.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import APIRouter

from nasim_api._version import __version__

if TYPE_CHECKING:
    from fastapi import FastAPI

router = APIRouter(tags=["meta"])


def service_card() -> dict[str, str]:
    """The Persian service card: name, version, docs and privacy links."""
    return {
        "نام": "NASIM API (نسیم)",
        "توضیح": "آب‌وهوا، کیفیت هوا، تصمیم‌ها و حافظ — فارسی‌محور برای مردم و هوش مصنوعی",
        "نسخه": __version__,
        "مستندات": "/docs",
        "وب‌اپ": "/",
        "حریم_خصوصی": "https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md",
        "مجوز": "MIT",
    }


@router.get("/about", operation_id="about_service")
def service_card_endpoint() -> dict[str, str]:
    """Service card (Persian)."""
    return service_card()


@router.get("/healthz", operation_id="healthz")
def healthz() -> dict[str, str]:
    """Liveness probe — no external calls, exempt from rate limiting."""
    return {"status": "ok", "version": __version__}


def register_meta(app: FastAPI, card_at_root: bool) -> None:
    """Include the meta router; in headless mode also serve ``/``."""
    if card_at_root:

        @app.get("/", include_in_schema=False)
        async def root_card() -> dict[str, str]:
            return service_card()

    app.include_router(router)
