# ADR 0001 — uv workspace monorepo with a pure-python core

- Status: accepted
- Date: 2026-12-03
- Scope: repository/tooling layout

## Context

NASIM will ship several artifacts (core library, MCP server, API, web PWA)
from one repository, on a 100%-free stack, with the core meant to be
open-sourced later.

## Decision

- Use **uv** workspaces (`pyproject.toml`, `uv.lock`) as the single
  Python/dependency manager. Root is a *virtual* project (`package = false`)
  depending on `nasim-core`; members live under `packages/*`.
- The core package uses the **src layout** (`packages/core/src/nasim`) and
  hatchling as the build backend; it is PyPI-ready without changes.
- **Dataset files ship inside the package** (`src/nasim/data/`) rather than a
  top-level `packages/core/data/` directory: wheels must carry their data,
  and `importlib.resources.files("nasim")` stays trivial and correct from
  wheel, sdist or source checkout. Each dataset dir includes an
  `ATTRIBUTION` note.
- Dev tooling (pytest, ruff, mypy, pip-audit) lives in the root
  `[dependency-groups] dev`; ruff/mypy configs are centralized at the root.

## Consequences

- One-command setup (`uv sync`) and one-command tests; CI reuses exactly that.
- The small deviation from the originally sketched `packages/core/data/`
  tree is deliberate and recorded here.
- When `nasim-mcp` arrives it will be its own distribution (own top-level
  package) importing `nasim-core`, to avoid two distributions fighting over
  the same top-level package.
