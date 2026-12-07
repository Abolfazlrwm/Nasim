"""Adapter tests — the wire format every compatible messenger must speak."""

from __future__ import annotations

import json

import httpx
import pytest
from nasim_tgbot.adapters import BotApiAdapter, BotApiError


def _client(recorder: list[tuple[str, dict]]) -> httpx.AsyncClient:
    def handler(request: httpx.Request) -> httpx.Response:
        recorder.append((request.url.path, json.loads(request.content.decode())))
        return httpx.Response(200, json={"ok": True, "result": {"ok": True}})

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


@pytest.mark.anyio
async def test_send_message_hits_the_bot_api_shape() -> None:
    calls: list[tuple[str, dict]] = []
    adapter = BotApiAdapter("https://api.example.org", "123:ABC", client=_client(calls))
    await adapter.send_message(42, "سلام", reply_markup={"a": 1})
    path, payload = calls[0]
    assert path.endswith("/bot123:ABC/sendMessage")
    assert payload == {"chat_id": 42, "text": "سلام", "reply_markup": {"a": 1}}


@pytest.mark.anyio
async def test_set_webhook_carries_the_secret() -> None:
    calls: list[tuple[str, dict]] = []
    adapter = BotApiAdapter("https://api.example.org", "123:ABC", client=_client(calls))
    await adapter.set_webhook("https://host/bot/webhook/S3CRET", "S3CRET")
    _, payload = calls[0]
    assert payload["url"] == "https://host/bot/webhook/S3CRET"
    assert payload["secret_token"] == "S3CRET"
    assert payload["allowed_updates"] == ["message", "callback_query"]


@pytest.mark.anyio
async def test_ok_false_is_an_honest_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": False, "description": "chat not found"})

    adapter = BotApiAdapter(
        "https://api.example.org",
        "123:ABC",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(BotApiError) as excinfo:
        await adapter.send_message(1, "x")
    assert "chat not found" in excinfo.value.description_fa
    assert excinfo.value.method == "sendMessage"


@pytest.mark.anyio
async def test_transport_failure_is_wrapped() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    adapter = BotApiAdapter(
        "https://api.example.org",
        "123:ABC",
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    with pytest.raises(BotApiError):
        await adapter.get_me()


@pytest.mark.anyio
async def test_request_logs_and_http_errors_omit_bot_credential(caplog) -> None:
    import logging

    credential = "fixture-bot-credential"
    caplog.set_level(logging.INFO, logger="httpx")
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(503))
    ) as client:
        adapter = BotApiAdapter("https://example.test", credential, client=client)
        with pytest.raises(BotApiError, match="503") as error:
            await adapter.get_me()
    assert credential not in str(error.value)
    assert credential not in caplog.text
