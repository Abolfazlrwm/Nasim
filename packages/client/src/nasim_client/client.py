"""The :class:`NasimClient` itself — typed surface, pluggable transport."""

from __future__ import annotations

import json as _json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from typing import Any, cast

Transport = Callable[[str, str, Mapping[str, str], Any], tuple[int, Mapping[str, str], bytes]]
"""(method, url, headers, json_body|None) -> (status, response headers, body bytes).

v0.2.0 added the fourth argument so ``POST /v1/chat`` (the chat endpoint)
is supported; ``GET`` callers keep passing ``None``."""


class NasimApiError(Exception):
    """An API-level error, carrying the server's honest Persian body."""

    def __init__(
        self,
        status: int,
        code: str,
        message_fa: str,
        hint_fa: str | None = None,
        request_id: str | None = None,
    ) -> None:
        self.status = status
        self.code = code
        self.message_fa = message_fa
        self.hint_fa = hint_fa
        self.request_id = request_id
        super().__init__(f"[{status}] {code}: {message_fa}")


def _error_from_body(status: int, raw: str) -> NasimApiError:
    """Turn an error envelope (JSON text) into a NasimApiError."""
    try:
        detail = (_json.loads(raw) or {}).get("detail", {}) or {}
    except ValueError:
        detail = {}
    return NasimApiError(
        status=status,
        code=str(detail.get("code", "http_error")),
        message_fa=str(detail.get("message_fa", f"خطای HTTP {status}")),
        hint_fa=detail.get("hint_fa"),
        request_id=detail.get("request_id"),
    )


StreamTransport = Callable[
    [str, str, Mapping[str, str], Any],
    tuple[int, Mapping[str, str], Iterator[str]],
]
"""(method, url, headers, json_body|None) -> (status, headers, decoded line iterator).

v1.4.0 addition for `POST /v1/chat/stream` (Server-Sent Events). On a
non-200 status the iterator yields the JSON error body as one line.
"""


def _read_and_close(error: urllib.error.HTTPError) -> bytes:
    """An HTTP error response is still an open connection: read it, then close it."""
    try:
        return error.read()
    finally:
        error.close()


def _lines(response: Any) -> Iterator[str]:
    """Decode an SSE body line by line; the connection closes when the
    caller finishes, stops early or drops the iterator."""
    with response:
        for line in response:
            yield line.decode("utf-8", errors="replace")


def urllib_stream_transport(timeout: float = 15.0) -> StreamTransport:
    """SSE transport: same stdlib urllib, but lines stay unbuffered."""

    def stream(
        method: str, url: str, headers: Mapping[str, str], json_body: Any = None
    ) -> tuple[int, Mapping[str, str], Iterator[str]]:
        all_headers = dict(headers)
        data = None
        if json_body is not None:
            data = _json.dumps(json_body).encode("utf-8")
            all_headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, method=method, headers=all_headers, data=data)
        response = urllib.request.urlopen(request, timeout=timeout)
        return response.status, dict(response.headers.items()), _lines(response)

    def failing(
        method: str, url: str, headers: Mapping[str, str], json_body: Any = None
    ) -> tuple[int, Mapping[str, str], Iterator[str]]:
        try:
            return stream(method, url, headers, json_body)
        except urllib.error.HTTPError as error:
            body = _read_and_close(error)
            return error.code, dict(error.headers.items()), iter([body.decode("utf-8")])

    return failing


def urllib_transport(timeout: float = 15.0) -> Transport:
    """The default transport: stdlib urllib over real HTTP(S)."""

    def transport(
        method: str, url: str, headers: Mapping[str, str], json_body: Any = None
    ) -> tuple[int, Mapping[str, str], bytes]:
        all_headers = dict(headers)
        data = None
        if json_body is not None:
            data = _json.dumps(json_body).encode("utf-8")
            all_headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, method=method, headers=all_headers, data=data)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers.items()), response.read()

    def failing(
        method: str, url: str, headers: Mapping[str, str], json_body: Any = None
    ) -> tuple[int, Mapping[str, str], bytes]:
        try:
            return transport(method, url, headers, json_body)
        except urllib.error.HTTPError as error:
            return error.code, dict(error.headers.items()), _read_and_close(error)

    return failing


class NasimClient:
    """Typed client for the public ``/v1`` surface (and service meta)."""

    def __init__(
        self,
        base_url: str = "",
        transport: Transport | None = None,
        timeout: float = 15.0,
        *,
        stream_transport: StreamTransport | None = None,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._transport = transport or urllib_transport(timeout)
        self._stream_transport = stream_transport or urllib_stream_transport(timeout)

    # ---- low level ----

    def _request(
        self,
        method: str,
        path: str,
        params: Mapping[str, Any] | None = None,
        json_body: Any = None,
    ) -> Any:
        url = self._base + path
        if params:
            clean = {k: str(v) for k, v in params.items() if v is not None}
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        status, _headers, body = self._transport(
            method, url, {"Accept": "application/json"}, json_body
        )
        payload = _json.loads(body.decode("utf-8")) if body else None
        if status >= 400:
            detail = (payload or {}).get("detail", {})
            raise NasimApiError(
                status=status,
                code=str(detail.get("code", "http_error")),
                message_fa=str(detail.get("message_fa", f"خطای HTTP {status}")),
                hint_fa=detail.get("hint_fa"),
                request_id=detail.get("request_id"),
            )
        return payload

    def _get(self, path: str, params: Mapping[str, Any] | None = None) -> Any:
        return self._request("GET", path, params)

    def _post(self, path: str, json_body: Any) -> Any:
        return self._request("POST", path, json_body=json_body)

    @staticmethod
    def _city(name: str) -> str:
        return urllib.parse.quote(name, safe="")

    # ---- service meta ----

    def about(self) -> dict[str, str]:
        return cast("dict[str, str]", self._get("/about"))

    def healthz(self) -> dict[str, str]:
        return cast("dict[str, str]", self._get("/healthz"))

    def openapi(self) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get("/openapi.json"))

    # ---- cities ----

    def search_cities(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        return cast("list[dict[str, Any]]", self._get("/v1/cities", {"q": query, "limit": limit}))

    def search_directory(
        self,
        query: str = "",
        *,
        province: str | None = None,
        has_coordinates: bool | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        """One page of administrative cities; next_offset is null at the end."""
        params = {
            "q": query,
            "province": province,
            "has_coordinates": has_coordinates,
            "offset": offset,
            "limit": limit,
        }
        return cast("dict[str, Any]", self._get("/v1/cities/directory", params))

    def directory_city(self, admin_id: int) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/cities/directory/{admin_id}"))

    def city(self, name: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/cities/{self._city(name)}"))

    # ---- weather & air (provider-backed) ----

    def weather(self, city: str, days: int = 1) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/weather/{self._city(city)}", {"days": days}))

    def air_quality(self, city: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/air-quality/{self._city(city)}"))

    def air_advice(self, city: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/air-advice/{self._city(city)}"))

    def alerts(self, city: str, **thresholds: float) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/alerts/{self._city(city)}", thresholds))

    def daily_brief(self, city: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/daily-brief/{self._city(city)}"))

    # ---- decisions ----

    def should_i(self, city: str, activity: str | None = None) -> dict[str, Any]:
        return cast(
            "dict[str, Any]",
            self._get(f"/v1/decisions/should-i/{self._city(city)}", {"activity": activity}),
        )

    def what_to_wear(self, city: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/decisions/what-to-wear/{self._city(city)}"))

    def compare(self, city_a: str, city_b: str, activity: str | None = None) -> dict[str, Any]:
        return cast(
            "dict[str, Any]",
            self._get("/v1/decisions/compare", {"a": city_a, "b": city_b, "activity": activity}),
        )

    # ---- Hafez ----

    def draw_verse(self, previous: int | None = None) -> dict[str, Any]:
        """Draw a couplet with its reading; exclude the previous card if provided."""
        return cast("dict[str, Any]", self._post("/v1/poetry/draw", {"previous": previous}))

    def fal(self, seed: str | None = None, day: str | None = None) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get("/v1/poetry/fal", {"seed": seed, "day": day}))

    def poetry_search(self, query: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get("/v1/poetry/search", {"q": query}))

    def poem_of_the_day(self) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get("/v1/poetry/poem-of-the-day"))

    def ghazal(self, number: int) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/poetry/ghazals/{number}"))

    def weather_poem(self, city: str) -> dict[str, Any]:
        return cast("dict[str, Any]", self._get(f"/v1/poetry/weather-poem/{self._city(city)}"))

    # ---- chat (v1.3.0) ----

    def _stream_lines(self, method: str, path: str, json_body: Any) -> tuple[int, Iterator[str]]:
        status, _headers, lines = self._stream_transport(
            method, self._base + path, {"Accept": "text/event-stream"}, json_body
        )
        return status, lines

    def chat_stream(
        self,
        message: str,
        city: str | None = None,
        history: list[tuple[str, str]] | None = None,
        *,
        directory_id: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Stream «چت با نسیم» over SSE (v1.4.0) — yields event dicts.

        Events: ``{"type": "meta", provider, model, remaining_today}``
        first, then ``{"type": "delta", text}`` per chunk, optionally
        ``{"type": "error", message_fa}`` after partial output, and a
        final ``{"type": "done"}``. HTTP-level failures (quota 429,
        disabled 503, validation 422) raise :class:`NasimApiError`
        before any event.
        """
        payload: dict[str, Any] = {"message": message}
        if city:
            payload["city"] = city
        if directory_id is not None:
            payload["directory_id"] = directory_id
        if history:
            payload["history"] = [{"role": role, "content": content} for role, content in history]
        status, lines = self._stream_lines("POST", "/v1/chat/stream", payload)
        if status >= 400:
            raise _error_from_body(status, "".join(lines))
        event_type, data = "", ""
        for line in lines:
            line = line.strip()
            if line.startswith("event:"):
                event_type = line[6:].strip()
            elif line.startswith("data:"):
                data = line[5:].strip()
            elif not line and event_type:
                payload_event: dict[str, Any] = {"type": event_type}
                if data:
                    payload_event.update(_json.loads(data))
                event_type, data = "", ""
                yield payload_event

    def chat(
        self,
        message: str,
        city: str | None = None,
        history: list[tuple[str, str]] | None = None,
        *,
        directory_id: int | None = None,
    ) -> dict[str, Any]:
        """One «چت با نسیم» exchange (server-side 10/day quota).

        ``history`` is an optional list of (role, content) pairs — the
        last few turns only; nothing is stored anywhere. Quota errors
        surface as :class:`NasimApiError` with status 429 and the
        Persian message.
        """
        payload: dict[str, Any] = {"message": message}
        if city:
            payload["city"] = city
        if directory_id is not None:
            payload["directory_id"] = directory_id
        if history:
            payload["history"] = [{"role": role, "content": content} for role, content in history]
        return cast("dict[str, Any]", self._post("/v1/chat", payload))
