"""The PyPI page lists exactly what the server registers."""

from __future__ import annotations

import asyncio
import pathlib
import re

from nasim_mcp.server import build_server

README = (pathlib.Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")


async def _registered() -> dict[str, list[str]]:
    server = build_server()
    return {
        "tools": [tool.name for tool in await server.list_tools()],
        "prompts": [prompt.name for prompt in await server.list_prompts()],
        "resources": [str(resource.uri) for resource in await server.list_resources()],
    }


def test_readme_names_every_tool_prompt_and_resource() -> None:
    registered = asyncio.run(_registered())
    missing = {
        kind: [name for name in names if f"`{name}`" not in README]
        for kind, names in registered.items()
    }
    assert not any(missing.values()), f"README.md is missing: {missing}"


def test_readme_counts_match_the_server() -> None:
    registered = asyncio.run(_registered())
    assert re.search(rf"\*\*{len(registered['tools'])} tools\*\*", README)
    assert f"**{len(registered['prompts'])} prompts:**" in README
