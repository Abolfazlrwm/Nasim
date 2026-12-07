# ADR 0009 — Packaging, PyPI publishing and the docs site

- Status: accepted; the publishing steps are superseded by
  [ADR 0022](0022-distribution-and-trusted-publishing.md)
- Date: 2026-12-04
- Scope: repository-wide (Phase 1 finale, v0.5.0)

## Context

Phase 1 closes with three infrastructure gaps: NASIM exists only as a
git clone (no PyPI distributions), releases are created manually via
the API, and documentation lives in scattered markdown files rendered
only on GitHub.

## Decisions

### 1. Two distributions, one workspace

`nasim-core` and `nasim-mcp` stay separate PyPI distributions (ADR 0001
workspace), built with hatchling via `uv build --all-packages`. Verified
locally: both sdists build wheels from source, and the core wheel ships
the bundled datasets (`cities.json`, `hafez.json`, `ATTRIBUTION.md`).
Each package carries its own README (self-contained sdists — a readme
outside the project dir would vanish when pip builds from sdist).

### 2. Release pipeline

`.github/workflows/release.yml` on `v*` tags: build → attach
distributions to the GitHub release via `gh` CLI (first-party tools
only) → optional PyPI publish. The PyPI step is gated on the repository
variable `ENABLE_PYPI_PUBLISH == 'true'` so nothing fails while trusted
publishing is not yet configured.

**One-time maintainer steps to go live on PyPI** (cannot be automated
from here):

1. Create a PyPI account and register the pending project names
   `nasim-core` and `nasim-mcp` (upload the first build with an API
   token, or use the "pending publisher" UI).
2. Configure trusted publishing on PyPI for both projects: GitHub
   workflow `release.yml`, environment `pypi`, publisher
   `Abolfazlrwm/Nasim`.
3. Set the repository variable `ENABLE_PYPI_PUBLISH=true` (repo →
   Settings → Secrets and variables → Actions → Variables).

Until then, installs work from git:
`uvx --from "nasim-mcp @ git+https://github.com/Abolfazlrwm/Nasim#subdirectory=packages/mcp" nasim-mcp`.

### 3. Docs site: MkDocs Material on GitHub Pages

`mkdocs.yml` + `docs/` guide pages, published by
`.github/workflows/docs.yml` with the official Pages actions
(`build_type=workflow`) and `mkdocs build --strict` in CI. Root
`PRIVACY.md`/`SECURITY.md` are included into the site with
`pymdownx.snippets` (bundled with Material) instead of being duplicated.
All ADRs are navigable in the site. Enabling Pages needs one maintainer
click (Settings → Pages → Source: GitHub Actions) or an API call; the
workflow is idempotent after that.

### 4. Composition APIs belong in core

`build_daily_brief` (`nasim.brief`) and `compare_cities`
(`nasim.decision`) take providers as explicit arguments (the core's
dependency-injection style), so they are reusable by the MCP server,
the PWA backend and tests alike — no hidden singletons in core.

## Consequences

- v0.5.0 is the Phase-1 finale: library + MCP + docs + release
  automation, with PyPI publication as a documented, opt-in flip.
- The strict docs build adds link-rot protection; snippet inclusion
  keeps privacy/security single-sourced.
- Release artifacts (sdists/wheels) are reproducible from any clone via
  `uv build --all-packages`.
