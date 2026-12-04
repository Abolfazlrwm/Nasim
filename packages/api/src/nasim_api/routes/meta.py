"""Service metadata: root info and health probe."""

from __future__ import annotations

from fastapi import APIRouter

from nasim_api._version import __version__

router = APIRouter(tags=["meta"])


@router.get("/")
def root() -> dict[str, str]:
    """Service card: name, version, docs and privacy links (Persian)."""
    return {
        "نام": "NASIM API (نسیم)",
        "توضیح": "آب‌وهوا، کیفیت هوا، تصمیم‌ها و حافظ — فارسی‌محور برای مردم و هوش مصنوعی",
        "نسخه": __version__,
        "مستندات": "/docs",
        "حریم_خصوصی": "https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md",
        "مجوز": "MIT",
    }


@router.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness probe — no external calls."""
    return {"status": "ok", "version": __version__}
