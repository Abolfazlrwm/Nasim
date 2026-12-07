"""Exception → HTTP mapping with honest Persian error bodies.

Every error response is JSON ``{"detail": {...}}`` with a Persian
``message_fa`` (and a ``hint_fa`` where an action helps), so the PWA
can show them verbatim. Validation errors are translated field by
field, and every error carries the ``request_id`` for correlation with
the server logs.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from httpx import HTTPError
from starlette.exceptions import HTTPException as StarletteHTTPException

from nasim.errors import CityNotFoundError, NasimError, ProviderError

if TYPE_CHECKING:
    from fastapi import FastAPI, Request

# pydantic v2 error type → Persian message (with simple {ctx} templates).
_VALIDATION_FA: dict[str, str] = {
    "int_parsing": "باید عدد صحیح باشد",
    "string_type": "باید متن باشد",
    "string_too_short": "متن کوتاه‌تر از حد مجاز است",
    "string_too_long": "متن بلندتر از حد مجاز است",
    "greater_than_equal": "باید بزرگ‌تر یا مساوی {ge} باشد",
    "less_than_equal": "باید کوچک‌تر یا مساوی {le} باشد",
    "greater_than": "باید بزرگ‌تر از {gt} باشد",
    "less_than": "باید کوچک‌تر از {lt} باشد",
    "enum": "مقدار باید یکی از گزینه‌های مجاز باشد",
    "missing": "این پارامتر الزامی است",
    "json_invalid": "بدنه‌ی JSON نامعتبر است",
}
_FALLBACK_VALIDATION_FA = "پارامتر نامعتبر است"

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _fa_digits(value: object) -> str:
    """English digits in a Persian sentence look wrong; translate them."""
    return str(value).translate(_FA_DIGITS)


# Starlette HTTP status → Persian message for non-route errors.
_STATUS_FA: dict[int, str] = {
    400: "درخواست نامعتبر است",
    404: "مسیر مورد نظر یافت نشد",
    405: "این متد روی این مسیر مجاز نیست",
    429: "تعداد درخواست‌ها بیش از حد مجاز است",
    500: "خطای داخلی سرور؛ بعداً دوباره تلاش کنید",
}


def _error_body(code: str, message_fa: str, hint_fa: str | None = None) -> dict[str, str]:
    body = {"code": code, "message_fa": message_fa}
    if hint_fa:
        body["hint_fa"] = hint_fa
    return body


def _with_request_id(request: Request, body: Mapping[str, object]) -> dict[str, object]:
    enriched = dict(body)
    request_id = getattr(request.state, "request_id", None)
    if request_id:
        enriched["request_id"] = request_id
    return enriched


def _json(
    status: int,
    body: dict[str, object],
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": body}, headers=headers)


def _translate(error: dict[str, object]) -> dict[str, str]:
    """One pydantic error → {field, message_fa, msg_en}."""
    template = _VALIDATION_FA.get(str(error.get("type")), _FALLBACK_VALIDATION_FA)
    message_fa = template
    context = error.get("ctx")
    if isinstance(context, Mapping):
        for key, value in context.items():
            message_fa = message_fa.replace("{" + str(key) + "}", _fa_digits(value))
    location = error.get("loc")
    parts = location if isinstance(location, list | tuple) else ()
    field = ".".join(str(part) for part in parts if part != "query")
    return {
        "field": field or str(error.get("loc", "")),
        "message_fa": message_fa,
        "msg_en": str(error.get("msg", "")),
    }


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        return _json(
            422,
            _with_request_id(
                request,
                {
                    "code": "validation_error",
                    "message_fa": "پارامترهای ورودی نامعتبر است؛",
                    "errors": [_translate(item) for item in error.errors()],
                },
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException) -> JSONResponse:
        if isinstance(error.detail, dict):  # Persian bodies raised by routes
            # headers (e.g. Retry-After) must survive the handler
            return _json(
                error.status_code,
                _with_request_id(request, error.detail),
                headers=error.headers,
            )
        message_fa = _STATUS_FA.get(error.status_code, str(error.detail) or "خطای پردازش درخواست")
        body = _error_body(f"http_{error.status_code}", message_fa)
        if error.status_code == 404:
            body["hint_fa"] = "فهرست مسیرها در مستندات: /docs"
        return _json(error.status_code, _with_request_id(request, body))

    @app.exception_handler(CityNotFoundError)
    async def city_not_found(request: Request, error: CityNotFoundError) -> JSONResponse:
        message_fa = getattr(error, "user_message_fa", None) or str(error)
        return _json(
            404,
            _with_request_id(
                request,
                _error_body(
                    "city_not_found",
                    message_fa or "شهری با این نام پیدا نشد",
                    "با /v1/cities?q=... نام شهر را جست‌وجو کنید و نام دقیق را بفرستید.",
                ),
            ),
        )

    @app.exception_handler(KeyError)
    async def missing_key(request: Request, error: KeyError) -> JSONResponse:
        return _json(
            404,
            _with_request_id(
                request,
                _error_body(
                    "not_found",
                    f"آیتم شماره‌ی {error.args[0]} در دیتاست نیست.",
                    "شماره‌ی غزل را بین ۱ و ۴۹۵ بفرستید.",
                ),
            ),
        )

    @app.exception_handler(ValueError)
    async def bad_request(request: Request, error: ValueError) -> JSONResponse:
        return _json(400, _with_request_id(request, _error_body("bad_request", str(error))))

    @app.exception_handler(HTTPError)
    async def upstream_error(request: Request, error: HTTPError) -> JSONResponse:
        return _json(
            502,
            _with_request_id(
                request,
                _error_body(
                    "upstream_error",
                    "سرویس داده‌ی بیرونی (Open-Meteo) پاسخ نداد؛ کمی بعد دوباره تلاش کنید.",
                ),
            ),
        )

    @app.exception_handler(ProviderError)
    async def provider_error(request: Request, error: ProviderError) -> JSONResponse:
        # Providers wrap upstream failures (rate limits, bad payloads) in
        # ProviderError — that is an upstream problem, not a 500 of ours.
        return _json(
            502,
            _with_request_id(
                request,
                _error_body(
                    "upstream_error",
                    "سرویس داده‌ی بیرونی (Open-Meteo) در دسترس نیست یا محدود شده؛ "
                    "کمی بعد دوباره تلاش کنید.",
                ),
            ),
        )

    @app.exception_handler(NasimError)
    async def nasim_error(request: Request, error: NasimError) -> JSONResponse:
        return _json(500, _with_request_id(request, _error_body("internal_error", str(error))))
