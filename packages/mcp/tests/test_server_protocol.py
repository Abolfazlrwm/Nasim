"""End-to-end tests over the real MCP stdio protocol (offline tools only).

Each test spawns the actual server entry point as a subprocess and talks
the MCP protocol to it — the same path Claude Desktop and other clients
take. No network is used: only offline tools are called here; live tools
are covered by the offline unit tests with fakes.
"""

from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def _session() -> AsyncIterator[ClientSession]:
    params = StdioServerParameters(command=sys.executable, args=["-m", "nasim_mcp.server"])
    async with stdio_client(params, errlog=None) as streams:
        read, write = streams
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


async def _registry() -> tuple[list[str], list[str], list[str], list[str]]:
    async with _session() as session:
        tools = [t.name for t in (await session.list_tools()).tools]
        prompts = [p.name for p in (await session.list_prompts()).prompts]
        resources = [str(r.uri) for r in (await session.list_resources()).resources]
        templates = [
            str(t.uri_template)
            for t in (await session.list_resource_templates()).resource_templates
        ]
        return tools, prompts, resources, templates


def test_registry_lists_everything() -> None:
    tools, prompts, resources, templates = asyncio.run(_registry())
    assert set(tools) >= {
        "search_cities",
        "get_city",
        "get_weather",
        "get_air_quality",
        "get_air_advice",
        "should_i",
        "what_to_wear",
        "fal_hafez",
        "search_poems",
        "poem_of_the_day",
        "weather_poem",
        "get_poem",
        "to_jalali",
        "to_gregorian",
        "get_daily_brief",
        "compare_cities",
    }
    assert set(prompts) == {"daily_brief", "fal_reading"}
    assert set(resources) >= {
        "nasim://about",
        "nasim://cities/attribution",
        "nasim://poetry/dataset-info",
    }
    assert "nasim://poetry/ghazal/{number}" in templates


async def _call_offline_tools() -> None:
    async with _session() as session:
        jalali = await session.call_tool("to_jalali", {"gregorian_date": "2026-12-04"})
        assert not jalali.is_error
        assert "۱۳ آذر ۱۴۰۵" in jalali.content[0].text

        hits = await session.call_tool("search_poems", {"query": "الا یا ایها الساقی"})
        assert "الساقی" in hits.content[0].text

        fal = await session.call_tool("fal_hafez", {"seed": "protocol-test"})
        assert "فال حافظ" in fal.content[0].text

        city = await session.call_tool("get_city", {"name": "یزد"})
        assert "یزد" in city.content[0].text


def test_offline_tools_answer_over_protocol() -> None:
    asyncio.run(_call_offline_tools())


async def _tool_error_is_reported() -> bool:
    async with _session() as session:
        result = await session.call_tool("get_city", {"name": "ناشناخته‌آباد"})
        return bool(result.is_error)


def test_unknown_city_returns_tool_error() -> None:
    assert asyncio.run(_tool_error_is_reported())


async def _read_resources() -> None:
    async with _session() as session:
        about = await session.read_resource("nasim://about")
        assert "NASIM" in about.contents[0].text  # type: ignore[union-attr]

        ghazal = await session.read_resource("nasim://poetry/ghazal/1")
        assert "الساقی" in ghazal.contents[0].text  # type: ignore[union-attr]


def test_resources_read_over_protocol() -> None:
    asyncio.run(_read_resources())


def test_prompt_renders_with_city() -> None:
    async def go() -> str:
        async with _session() as session:
            result = await session.get_prompt("daily_brief", {"city": "تهران"})
            return result.messages[0].content.text  # type: ignore[union-attr]

    text = asyncio.run(go())
    assert "تهران" in text
    assert "get_daily_brief" in text


@pytest.mark.parametrize("uri", ["nasim://poetry/ghazal/99999"])
def test_invalid_ghazal_resource_errors(uri: str) -> None:
    async def go() -> bool:
        async with _session() as session:
            result = await session.read_resource(uri)
            # protocol may raise OR return an error payload; both are acceptable
            return bool(getattr(result, "isError", False))

    try:
        errored = asyncio.run(go())
    except Exception:
        errored = True
    assert errored
