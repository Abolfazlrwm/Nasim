"""Tool registration for the NASIM MCP server."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nasim_mcp.tools import alerts, brief, calendar, chat, cities, conditions, decision, poetry

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

_ALL_MODULES = (cities, conditions, alerts, decision, poetry, calendar, brief, chat)


def register_all(server: MCPServer) -> None:
    """Register every tool module onto the server."""
    for module in _ALL_MODULES:
        module.register(server)
