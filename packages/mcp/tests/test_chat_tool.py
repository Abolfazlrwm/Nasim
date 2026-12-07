"""chat_with_nasim over the real MCP stdio protocol (echo provider).

The subprocess inherits the environment, so the tests set
NASIM_CHAT_PROVIDER=echo for a deterministic offline run and clear any
real key; the quota path is exercised by spending the daily budget.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def _session(env_overrides: dict[str, str | None]) -> AsyncIterator[ClientSession]:
    # stdio_client uses a minimal env when none is given — pass ours
    import os

    env = {k: v for k, v in os.environ.items() if not k.startswith("NASIM_CHAT_")}
    env.update({k: v for k, v in env_overrides.items() if v is not None})
    params = StdioServerParameters(command=sys.executable, args=["-m", "nasim_mcp.server"], env=env)
    async with stdio_client(params, errlog=None) as streams:
        read, write = streams
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def _chat_once(message: str, city: str | None = None) -> dict[str, object]:
    async with _session({"NASIM_CHAT_PROVIDER": "echo"}) as session:
        arguments: dict[str, object] = {"message": message}
        if city:
            arguments["city"] = city
        result = await session.call_tool("chat_with_nasim", arguments)
        return json.loads(result.content[0].text)  # type: ignore[union-attr]


def test_chat_tool_lists_in_registry() -> None:
    async def registry() -> list[str]:
        async with _session({"NASIM_CHAT_PROVIDER": "echo"}) as session:
            return [t.name for t in (await session.list_tools()).tools]

    assert "chat_with_nasim" in asyncio.run(registry())


def test_chat_answers_with_echo_and_provenance() -> None:
    reply = asyncio.run(_chat_once("امروز چقدر گرم است؟", city="تهران"))
    assert "(حالت آزمایشی)" in str(reply["پاسخ"])
    assert reply["فراهم‌کننده"] == "echo"
    assert reply["پیام‌های_باقی‌مانده_امروز"] == 9


def test_chat_quota_shows_up_as_an_honest_note() -> None:
    async def spend_all() -> dict[str, object]:
        async with _session({"NASIM_CHAT_PROVIDER": "echo"}) as session:
            for _ in range(10):
                result = await session.call_tool("chat_with_nasim", {"message": "پیام"})
                payload = json.loads(result.content[0].text)  # type: ignore[union-attr]
                assert "سهمیه" not in payload
            result = await session.call_tool("chat_with_nasim", {"message": "پیام"})
            return json.loads(result.content[0].text)  # type: ignore[union-attr]

    reply = asyncio.run(spend_all())
    assert "سهمیه" in reply
    assert "۱۰ پیام در روز" in str(reply["سهمیه"])
    assert "نیمه‌شب" in str(reply["بازنشانی"])


@pytest.mark.parametrize("key_var", ["NASIM_CHAT_API_KEY"])
def test_without_key_the_tool_is_honest(key_var: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NASIM_CHAT_PROVIDER", "gemini")
    monkeypatch.delenv(key_var, raising=False)

    async def ask() -> dict[str, object]:
        async with _session({}) as session:
            result = await session.call_tool("chat_with_nasim", {"message": "سلام"})
            return json.loads(result.content[0].text)  # type: ignore[union-attr]

    reply = asyncio.run(ask())
    assert "چت" in reply
    assert "NASIM_CHAT_API_KEY" in str(reply["چت"])


def test_mcp_can_select_installed_ollama_model_without_cloud_key(monkeypatch) -> None:
    from nasim_mcp.tools import chat

    monkeypatch.setattr(chat, "_engine", None)
    monkeypatch.setenv("NASIM_CHAT_PROVIDER", "ollama")
    monkeypatch.setenv("NASIM_CHAT_MODEL", "fixture-local-model")
    monkeypatch.delenv("NASIM_CHAT_API_KEY", raising=False)
    provider = chat._chat_engine().provider
    assert provider is not None and provider.name == "ollama"
    assert provider.model == "fixture-local-model"
