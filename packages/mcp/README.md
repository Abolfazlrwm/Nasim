# nasim-mcp

**A Model Context Protocol server that gives AI assistants a Persian-first
view of Iran:** city search, live weather and air quality, a transparent
decision engine, exact Jalali dates and the complete divan of Hafez. Built on
[nasim-core](https://pypi.org/project/nasim-core/), part of
[NASIM (نسیم)](https://abolfazlrwm.github.io/Nasim/).

[![CI](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml/badge.svg)](https://github.com/Abolfazlrwm/Nasim/actions/workflows/ci.yml)
[![Docs](https://img.shields.io/badge/docs-MCP%20guide-0f766e)](https://abolfazlrwm.github.io/Nasim/mcp/)
[![PyPI](https://img.shields.io/pypi/v/nasim-mcp)](https://pypi.org/project/nasim-mcp/)
[![Python versions](https://img.shields.io/pypi/pyversions/nasim-mcp)](https://pypi.org/project/nasim-mcp/)

## What the server exposes

**18 tools**

| Domain | Tools |
| --- | --- |
| Cities | `search_cities`, `get_city` |
| Conditions | `get_weather`, `get_air_quality`, `get_air_advice`, `get_alerts` |
| Decisions | `should_i`, `what_to_wear`, `compare_cities` |
| Calendar | `to_jalali`, `to_gregorian` |
| Poetry | `fal_hafez`, `search_poems`, `poem_of_the_day`, `get_poem`, `weather_poem` |
| Composition | `get_daily_brief` |
| Chat (optional) | `chat_with_nasim` |

**2 prompts:** `daily_brief` (a morning card for a city) and `fal_reading`
(an honest presentation of a Hafez reading).

**Resources:** `nasim://about`, `nasim://cities/attribution`,
`nasim://poetry/dataset-info` and the template
`nasim://poetry/ghazal/{number}` for any of the 495 ghazals.

All user-facing text is Persian. Weather and air-quality values are labelled
as model estimates, not ground measurements, and readings keep their
disclaimer.

## Install

```bash
pip install nasim-mcp
# or run it without installing:
uvx nasim-mcp
```

Python 3.11 or newer. The server speaks MCP over **stdio**, the transport
every desktop client supports.

## Connect a client

Claude Desktop, Cursor, Cline, Continue and other MCP clients accept the
same entry:

```json
{
  "mcpServers": {
    "nasim": {
      "command": "uvx",
      "args": ["nasim-mcp"]
    }
  }
}
```

With a regular `pip install`, use `"command": "nasim-mcp"` and no arguments.
To run the latest source instead of a release:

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

## Optional chat tool

`chat_with_nasim` answers through a language model with the selected city's
real weather as context. It stays disabled, with an honest Persian message,
until the server environment provides a provider:

| Variable | Meaning | Default |
| --- | --- | --- |
| `NASIM_CHAT_PROVIDER` | `gemini`, `openrouter` or `ollama` | `gemini` |
| `NASIM_CHAT_API_KEY` | Provider key (not needed for a local Ollama) | unset |
| `NASIM_CHAT_MODEL` | Model id; required for Ollama | provider default |
| `NASIM_CHAT_DAILY_QUOTA` | Messages per identity per Tehran day | `10` |
| `NASIM_CHAT_DAILY_BUDGET` | Messages per day across all identities | `200` |

## Design

- **No state, no telemetry.** Nothing is stored; the only outbound calls are
  the Open-Meteo requests a tool needs (TTL-cached in memory) and, when
  configured, the chat provider.
- **Tested through the protocol.** Unit tests call each tool's implementation
  with offline fakes, and a protocol suite starts the real server as a
  subprocess and talks MCP over stdio, the same path clients use.
- **Typed.** Strict mypy with one documented override for the MCP SDK's
  untyped decorators.

## Links

- MCP guide: <https://abolfazlrwm.github.io/Nasim/mcp/>
- Source and issues: <https://github.com/Abolfazlrwm/Nasim>
- Changelog: <https://github.com/Abolfazlrwm/Nasim/blob/main/CHANGELOG.md>
- Privacy: <https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md>

Licensed under MIT. The data the tools return comes from `nasim-core`,
which documents its own data licenses.
