# ADR 0008 — MCP server: official SDK 2.x, stdio transport, decorator pattern

- Status: accepted
- Date: 2026-12-04
- Scope: packages/mcp

## Context

v0.4.0 must expose every Phase-1 capability to MCP clients (Claude
Desktop, Cursor, Cline, Continue, Gemini CLI, local models). The official
Python SDK (`mcp`) moved to 2.x in late 2026: `FastMCP` was renamed to
`MCPServer` (`mcp.server.mcpserver`), result models use snake_case
(`is_error`, `resource_templates`), and the package ships **without a
`py.typed` marker** (types live in the separate `mcp-types` distribution).

## Decision

1. **SDK**: `mcp>=2.3.0` (MIT) — current major, not a `<2` pin. Verified
   end-to-end: 14 tools, 2 prompts, 4 resources (one template) over real
   stdio.
2. **Transport**: stdio only for v0.4.0. It is the universal local-client
   transport; HTTP/SSE can be added later behind the same `build_server()`
   (the SDK supports `transport="streamable-http"` without code changes).
3. **Registration pattern**: domain modules (`tools/cities.py`,
   `tools/conditions.py`, `tools/decision.py`, `tools/poetry.py`,
   `tools/calendar.py`) each expose `register(server: MCPServer)`.
   Business logic lives in module-level `*_impl` functions so tests call
   them directly; the decorated closures only wire them onto the server.
4. **Typing**: strict mypy with one documented override
   (`disallow_untyped_decorators = false` for `nasim_mcp.*`) because the
   SDK's decorators resolve to `Any` without py.typed. Decorated
   functions themselves stay fully annotated.
5. **Test strategy**:
   - unit tests over `*_impl` with offline fakes (`fakes.py`: synthetic
     `WeatherForecast` / `AirQuality`) — no network anywhere;
   - one protocol suite spawning the real server entry point as a
     subprocess and speaking MCP over stdio via `ClientSession`
     (`test_server_protocol.py`) — covers listing, calls, error
     propagation, resource reading and prompts, exactly like a client.
6. **Provider injection**: weather/AQI tools resolve providers through
   `nasim_mcp.context` (lazy singletons with the providers' built-in TTL
   caches) and accept optional overrides in `*_impl` for tests.

## Consequences

- Upgrading the SDK major again will require a migration pass (2.x
  already renamed FastMCP→MCPServer); the protocol tests pin the surface
  we depend on.
- The strict-mypy override is scoped to `nasim_mcp.*` only; core stays
  fully strict.
- Live tools are integration-tested only through fakes; the optional
  `-m integration` marker (opt-in, never in CI) remains the place for
  real-network checks.
