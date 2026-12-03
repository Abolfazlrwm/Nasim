# Security Policy

## Reporting a vulnerability

**Please do not open a public issue for security problems** (the repository
is private, but the rule still applies to any future mirrors/forks).

Contact: **TODO(owner): provide a preferred email or private channel** — the
repository owner has not designated a public contact address yet. Until then,
open a private message to the repository owner on GitHub
(`Abolfazlrwm`) or email via the GitHub-provided contact if enabled.

Include: what the vulnerability is, how to reproduce it, the affected
version, and (if possible) a suggested fix. You will get an acknowledgment
within a reasonable time and a fix or mitigation plan.

## Supported versions

| Version | Supported |
| --- | --- |
| v0.1.x | yes (current) |
| < 0.1.0 | no |

## Security engineering rules (enforced in CI and review)

- No secrets in the repository: `.env*` (except `.env.example`) is
  git-ignored; CI/CD uses GitHub- or Vercel-scoped secrets only.
- Least-privilege tokens: the GitHub token used for automation needs only
  `repo` scope on this one repository; the Vercel token only Phase-2
  deployment scopes.
- Dependency audit (`pip-audit`) runs in CI.
- All external inputs are validated (Pydantic models, typed providers);
  provider failures raise typed errors instead of leaking stack traces.
- Later phases add: rate limiting per IP/user, API-key hashing
  (`key_hash` only), Row-Level Security on all user tables, CORS locked to
  our origins, and a dependency-audit step for the web app (`npm audit`).
