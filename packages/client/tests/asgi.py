"""A minimal ASGI adapter so client contract tests drive the real
FastAPI app in-process — stdlib only, no httpx, no socket. Supports the
v1.3.0 POST transport (json_body) as well as plain GETs."""

from __future__ import annotations

import asyncio
import json as _json
from collections.abc import Mapping
from typing import Any
from urllib.parse import unquote, urlsplit

from nasim_client.client import Transport


def asgi_transport(app: Any) -> Transport:  # a FastAPI/ASGI app
    def transport(
        method: str, url: str, headers: Mapping[str, str], json_body: Any = None
    ) -> tuple[int, Mapping[str, str], bytes]:
        parsed = urlsplit(url)
        status = 0
        raw_headers: list[tuple[bytes, bytes]] = []
        request_body = _json.dumps(json_body).encode("utf-8") if json_body is not None else b""
        body = bytearray()
        received = {"done": False}

        async def receive() -> dict[str, Any]:
            # one body message, then disconnect — streaming responses
            # keep calling receive until they see it
            if not received["done"]:
                received["done"] = True
                return {"type": "http.request", "body": request_body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message: Mapping[str, Any]) -> None:
            nonlocal status, raw_headers, body
            if message["type"] == "http.response.start":
                status = int(message["status"])
                raw_headers = list(message["headers"])
            else:
                body += message.get("body", b"")

        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1",
            "method": method,
            "scheme": "http",
            "path": unquote(parsed.path),
            "raw_path": parsed.path.encode(),
            "query_string": parsed.query.encode(),
            "headers": [
                *[(k.lower().encode(), v.encode()) for k, v in headers.items()],
                *([(b"content-type", b"application/json")] if json_body is not None else []),
            ],
            "client": ("client-tests", 54321),
            "server": ("testserver", 80),
        }
        asyncio.run(app(scope, receive, send))
        response_headers = {key.decode(): value.decode() for key, value in raw_headers}
        return status, response_headers, bytes(body)

    return transport


def json_body(body: bytes) -> object:
    return _json.loads(body.decode("utf-8"))
