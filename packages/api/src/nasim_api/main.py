"""App factory: CORS, error handlers, routers and OpenAPI metadata.

``build_app`` is pure composition — tests inject fakes through FastAPI's
``dependency_overrides`` and production uses the Open-Meteo singletons
from :mod:`nasim_api.deps`.
"""

from __future__ import annotations

import os
from collections.abc import Sequence

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import nasim_api
from nasim_api.errors import register_exception_handlers
from nasim_api.routes import register_routes

_DESCRIPTION = """NASIM (نسیم) HTTP API — Persian weather, air quality & Hafez.

فارسی‌محور: توضیح‌ها فارسی، مقادیر فارسی، خطاها با پیام فارسی و برچسب‌های صداقت
(«برآورد مدل، نه ایستگاه زمینی»).

**داده‌ها**: شهرها (GeoNames، CC BY 4.0) · آب‌وهوا و کیفیت هوا (Open-Meteo، رایگان و بدون کلید) ·
شعر حافظ (متن‌های مالکیت عموم). مجوز کد: MIT.
"""


def _cors_origins_from_env() -> list[str]:
    raw = os.getenv("NASIM_CORS_ORIGINS", "*")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def build_app(cors_origins: Sequence[str] | None = None) -> FastAPI:
    """Build the FastAPI app; ``cors_origins`` defaults to the env var."""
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
        openapi_tags=[
            {"name": "meta", "description": "اطلاعات سرویس و سلامت"},
            {"name": "cities", "description": "جست‌وجوی فازی و دریافت شهرها"},
            {"name": "weather", "description": "وضعیت فعلی و پیش‌بینی (Open-Meteo)"},
            {"name": "air-quality", "description": "شاخص AQI آمریکا و توصیه‌ی گروه‌محور"},
            {"name": "decisions", "description": "should_i، what_to_wear و مقایسه‌ی شهرها"},
            {"name": "daily-brief", "description": "کارت صبحگاهی مرکب"},
            {"name": "poetry", "description": "فال حافظ، جست‌وجو و شعر روز"},
        ],
    )

    origins = list(cors_origins) if cors_origins is not None else _cors_origins_from_env()
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "OPTIONS"],
            allow_headers=["*"],
        )

    register_exception_handlers(app)
    register_routes(app)
    return app


def main() -> None:
    """Console-script entry point: run uvicorn with env-driven host/port."""
    import uvicorn

    uvicorn.run(
        "nasim_api.app:app",
        host=os.getenv("NASIM_HOST", "0.0.0.0"),
        port=int(os.getenv("NASIM_PORT", "8000")),
    )
