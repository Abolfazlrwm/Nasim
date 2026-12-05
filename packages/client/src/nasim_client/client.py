"""The :class:`NasimClient` itself — typed surface, pluggable transport."""

from __future__ import annotations

import json as _json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from typing import Any, cast

Transport = Callable[[str, str, Mapping[str, str]], tuple[int, Mapping[str, str], bytes]]
"""(method, url, headers) -> (status, response headers, body bytes)."""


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


def urllib_transport(timeout: float = 15.0) -> Transport:
    """The default transport: stdlib urllib over real HTTP(S)."""

    def transport(
        method: str, url: str, headers: Mapping[str, str]
    ) -> tuple[int, Mapping[str, str], bytes]:
        request = urllib.request.Request(url, method=method, headers=dict(headers))
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers.items()), response.read()

    def failing(
        method: str, url: str, headers: Mapping[str, str]
    ) -> tuple[int, Mapping[str, str], bytes]:
        try:
            return transport(method, url, headers)
        except urllib.error.HTTPError as error:
            return error.code, dict(error.headers.items()), error.read()

    return failing


class NasimClient:
    """Typed client for the public ``/v1`` surface (and service meta)."""

    def __init__(
        self,
        base_url: str = "",
        transport: Transport | None = None,
        timeout: float = 15.0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._transport = transport or urllib_transport(timeout)

    # ---- low level ----

    def _request(self, method: str, path: str, params: Mapping[str, Any] | None = None) -> Any:
        url = self._base + path
        if params:
            clean = {k: str(v) for k, v in params.items() if v is not None}
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        status, _headers, body = self._transport(method, url, {"Accept": "application/json"})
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
