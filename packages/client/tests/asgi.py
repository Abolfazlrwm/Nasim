"""A minimal ASGI adapter so client contract tests drive the real
FastAPI app in-process — stdlib only, no httpx, no socket."""

from __future__ import annotations

import asyncio
import json as _json
from collections.abc import Mapping
from urllib.parse import unquote, urlsplit

from nasim_client.client import Transport


def asgi_transport(app) -> Transport:
    def transport(
        method: str, url: str, headers: Mapping[str, str]
    ) -> tuple[int, Mapping[str, str], bytes]:
        parsed = urlsplit(url)
        captured: dict[str, object] = {}

        async def receive() -> dict[str, object]:
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message: Mapping[str, object]) -> None:
            if message["type"] == "http.response.start":
                captured["status"] = message["status"]
                captured["headers"] = message["headers"]
            else:
                captured["body"] = captured.get("body", b"") + message.get("body", b"")

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": unquote(parsed.path),
            "raw_path": parsed.path.encode(),
            "query_string": parsed.query.encode(),
            "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            "client": ("client-tests", 54321),
            "server": ("testserver", 80),
        }
        asyncio.run(app(scope, receive, send))
        response_headers = {
            key.decode(): value.decode() for key, value in captured.get("headers", [])
        }
        return int(captured["status"]), response_headers, bytes(captured.get("body", b""))

    return transport


def json_body(body: bytes) -> object:
    return _json.loads(body.decode("utf-8"))
