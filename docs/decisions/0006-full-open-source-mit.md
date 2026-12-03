# ADR 0006 — Full open source under MIT (supersedes ADR 0005)

- Status: accepted
- Date: 2026-12-03
- Scope: licensing

## Context

ADR 0005 planned a proprietary phase followed by a possible dual-license
split. The project owner has now decided otherwise: **NASIM must be fully
free to use and completely open source — everything of it.** The repository
becomes public. Contact channels for the project were also provided
(email `abolfazlranjbaran.dev@gmail.com`, Telegram `@Abolfazl_rwm`).

## Decision

- The entire repository (core, future MCP/API/web layers, docs, tooling) is
  licensed under the **MIT License**, copyright Abolfazl Ranjbaran. Free use,
  modification, distribution and commercial use are allowed without
  restrictions beyond the license text.
- The repository visibility changes from private to **public**.
- Third-party data keeps its own licenses and attribution (GeoNames and
  Open-Meteo data under CC BY 4.0 — attribution obligations remain in
  NOTICE.md even under MIT for our own code).
- ADR 0005 is **superseded**, not deleted: history stays honest.

## Consequences

- No proprietary blockers on any layer; the core/MCP/API/web split no longer
  has licensing significance, only architectural one.
- Publishing to PyPI/npm is now permissible once packaging is verified
  (planned v0.5.0).
- NOTICE.md must keep tracking data licenses; MIT covers our code only.
- Security policy contact is real now (SECURITY.md), no placeholders.
