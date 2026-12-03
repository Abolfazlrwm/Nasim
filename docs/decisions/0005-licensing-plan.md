# ADR 0005 — Licensing plan (proprietary now, dual-license later)

- Status: **superseded by [ADR 0006](0006-full-open-source-mit.md)** (full
  MIT open source, 2026-12-03) — kept for history
- Date: 2026-12-03
- Scope: licensing

## Context

The repository is private during development. The owner intends to release
the core library under a permissive license eventually, while keeping the
hosted service, brand and product assets closed. Data sources carry their
own attribution requirements.

## Decision

- Now: proprietary **"All rights reserved — private repository"** LICENSE;
  no open-source license, no PyPI/npm publishing while private.
- Architecture keeps `packages/core` clean of framework/service concerns so
  it can be extracted into an open-source repo without rewrites.
- Later (owner's call, not before): **dual-license split** —
  - `nasim-core` (+ possibly `nasim-mcp`): MIT or Apache-2.0 (decision at
    that time; Apache-2.0 if patent protection matters),
  - hosted service, web app, brand "نسیم/NASIM", product assets: stay
    proprietary/closed.
- Bundled data keeps its own license and attribution (`NOTICE.md`,
  `data/ATTRIBUTION`); poetry data will only be bundled after license
  verification (see docs/data-sources.md).

## Consequences

- Contributors (for now, the owner and their agents) must not paste the
  LICENSE text into an open-source template or publish the repo.
- The core stays import-isolated: no FastAPI/MCP/Next.js knowledge leaks in.
