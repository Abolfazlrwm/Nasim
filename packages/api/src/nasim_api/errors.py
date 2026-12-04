"""Exception → HTTP mapping with honest Persian error bodies.

Every error response is JSON ``{"detail": {...}}`` with a Persian
``message_fa`` (and a ``hint_fa`` where an action helps), so the PWA
can show them verbatim.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi.responses import JSONResponse
from httpx import HTTPError

from nasim.errors import CityNotFoundError, NasimError

if TYPE_CHECKING:
    from fastapi import FastAPI, Request


def _error_body(code: str, message_fa: str, hint_fa: str | None = None) -> dict[str, str]:
    body = {"code": code, "message_fa": message_fa}
    if hint_fa:
        body["hint_fa"] = hint_fa
    return body


def _json(status: int, body: dict[str, str]) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": body})


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(CityNotFoundError)
    async def city_not_found(request: Request, error: CityNotFoundError) -> JSONResponse:
        message_fa = getattr(error, "user_message_fa", None) or str(error)
        return _json(
            404,
            _error_body(
                "city_not_found",
                message_fa or "شهری با این نام پیدا نشد",
                "با /v1/cities?q=... نام شهر را جست‌وجو کنید و نام دقیق را بفرستید.",
            ),
        )

    @app.exception_handler(KeyError)
    async def missing_key(request: Request, error: KeyError) -> JSONResponse:
        return _json(
            404,
            _error_body(
                "not_found",
                f"آیتم شماره‌ی {error.args[0]} در دیتاست نیست.",
                "شماره‌ی غزل را بین ۱ و ۴۹۵ بفرستید.",
            ),
        )

    @app.exception_handler(ValueError)
    async def bad_request(request: Request, error: ValueError) -> JSONResponse:
        return _json(400, _error_body("bad_request", str(error)))

    @app.exception_handler(HTTPError)
    async def upstream_error(request: Request, error: HTTPError) -> JSONResponse:
        return _json(
            502,
            _error_body(
                "upstream_error",
                "سرویس داده‌ی بیرونی (Open-Meteo) پاسخ نداد؛ کمی بعد دوباره تلاش کنید.",
            ),
        )

    @app.exception_handler(NasimError)
    async def nasim_error(request: Request, error: NasimError) -> JSONResponse:
        return _json(500, _error_body("internal_error", str(error)))
