# nasim-mcp — NASIM MCP server

Persian-first MCP server exposing NASIM's Phase-1 capabilities:

- **17 tools** — Iranian city search (fuzzy Persian), live weather and
  US-EPA air quality (Open-Meteo, TTL-cached), the decision engine
  (`should_i`, `what_to_wear`, `compare_cities`), Jalali calendar
  conversions, the full Hafez experience (`fal_hafez`, `search_poems`,
  `poem_of_the_day`, `weather_poem`, `get_poem`) and the composed
  `get_daily_brief` morning card.
- **2 prompts** — `daily_brief` (morning brief for a city) and
  `fal_reading` (an honest fal presentation).
- **Resources** — project info, data attributions, poetry dataset
  provenance, and `nasim://poetry/ghazal/{number}` (any ghazal, 1–495).

All user-facing text is Persian; outputs carry honest labels (model
estimates, not measurements) and disclaimers.

## Run

```bash
# inside the repository workspace
uv run nasim-mcp

# standalone
uv run python -m nasim_mcp.server
```

## Claude Desktop / Cursor / Cline config

```json
{
  "mcpServers": {
    "nasim": {
      "command": "uv",
      "args": [
        "--directory", "/absolute/path/to/Nasim",
        "run", "nasim-mcp"
      ]
    }
  }
}
```

Remote install via uvx (PEP 508 direct reference):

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

## Design notes

- Transport: **stdio** (the standard for local MCP clients). No server
  state beyond in-process TTL caches; nothing is persisted, nothing
  phones home except the Open-Meteo calls a tool triggers (see
  PRIVACY.md).
- Tests: unit tests call `*_impl` functions directly with offline fakes;
  one protocol suite spawns the real server as a subprocess and talks
  MCP over stdio (the same path clients take). No test touches the
  network.
- The `mcp` SDK (2.x) ships without a `py.typed` marker, so strict mypy
  has one documented override (`disallow_untyped_decorators`) for the
  decorator-registration modules — see pyproject.toml and ADR 0008.
