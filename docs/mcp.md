# MCP Server

`nasim-mcp` puts all of NASIM behind the **Model Context Protocol** so
any MCP client — Claude Desktop, Cursor, Cline, Continue, Gemini CLI,
local models — can use it. The server runs locally over stdio, keeps
no history, and only talks to Open-Meteo when a live tool is called
([privacy](privacy.md)).

## Setup

Add NASIM to your client config (shown for Claude Desktop's
`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "nasim": {
      "command": "uv",
      "args": ["--directory", "/absolute/path/to/Nasim", "run", "nasim-mcp"]
    }
  }
}
```

Remote install via uvx (no clone):

```json
{
  "mcpServers": {
    "nasim": {
      "command": "uvx",
      "args": [
        "--from",
        "nasim-mcp @ git+https://github.com/Abolfazlrwm/Nasim#subdirectory=packages/mcp",
        "nasim-mcp"
      ]
    }
  }
}
```

Then ask in Persian: «فال امروز من چیه؟» / «الان تو رشت ورزش بکنم؟» /
«تهران و شیراز کدوم برای پیک‌نیک بهتره؟»

## Tools (16)

| Domain | Tools |
| --- | --- |
| Cities | `search_cities` (typo/orthography-tolerant), `get_city` |
| Weather & air | `get_weather` (current + 16 days, Jalali dates), `get_air_quality` (US-EPA + EPA palette), `get_air_advice` (group-specific + medical disclaimer) |
| Decisions | `should_i`, `what_to_wear`, `compare_cities` |
| Poetry | `fal_hafez`, `search_poems`, `poem_of_the_day`, `weather_poem`, `get_poem` |
| Calendar | `to_jalali`, `to_gregorian` |
| Composition | `get_daily_brief` (the full morning card as one tool) |

Tool descriptions are Persian, outputs use Persian keys, and errors
are helpful Persian messages (e.g. unknown city → use `search_cities`).

## Prompts (2) and resources

- **Prompts**: `daily_brief(city)` — narrate the morning card warmly;
  `fal_reading(seed?)` — present a fal honestly (NASIM's own
  interpretation, disclaimer kept).
- **Resources**: `nasim://about`, `nasim://cities/attribution`,
  `nasim://poetry/dataset-info`, and the template
  `nasim://poetry/ghazal/{number}` for any of the 495 ghazals.

Server `instructions` teach clients the intended flow: resolve city
names with `search_cities` first, keep the disclaimers, answer in
Persian.

## Design notes

Stdio-only for now (the universal local transport); HTTP/SSE can be
added later behind the same `build_server()`. Tests speak the real
protocol: one suite spawns the actual server as a subprocess and talks
MCP over stdio — the same path clients take. See ADR 0008 for the
full reasoning.
