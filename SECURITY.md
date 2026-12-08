# Security Policy

The NASIM project takes the security of its users seriously — the
service is meant for public, everyday use by Persian speakers, and it
must stay safe, honest and privacy-preserving.

## Reporting a vulnerability

**Please do not open a public issue for security problems.** Report
privately:

- Email: **abolfazlranjbaran.dev@gmail.com** (subject: `[nasim-security]`)
- Telegram: **[@Abolfazl_rwm](https://t.me/Abolfazl_rwm)**
- Preferred: GitHub **[private vulnerability reporting](https://github.com/Abolfazlrwm/Nasim/security/advisories/new)**
  (Security → Report a vulnerability).

Include what the vulnerability is, how to reproduce it, the affected
version and (if possible) a suggested fix. You will get an
acknowledgement within **72 hours**, a status update at least every
**7 days**, and a fix or mitigation plan before any public disclosure.
Reporters are credited in the release notes unless they prefer to stay
anonymous.

## Supported versions

| Version | Supported |
| --- | --- |
| 1.12.x | ✅ security fixes (current) |
| 1.11.x | ⚠️ critical fixes only until 2027-06-30 — upgrade |
| < 1.11 | ❌ upgrade first |

Python packages on PyPI follow the release they ship in (for example
`nasim-api` 0.18.x belongs to 1.12.x).

Native companion builds (APK, Windows, iOS) are unsigned evaluation previews;
install them only from this repository's releases and verify the published
SHA-256 checksums.

## Security engineering rules (enforced in CI and review)

- No secrets in the repository: `.env*` (except `.env.example`) is
  git-ignored; CI/CD uses GitHub-scoped secrets only.
- Least-privilege tokens: the GitHub token used for automation needs
  only `repo` scope on this one repository.
- Dependency audit (`pip-audit` against the hash-pinned lock) runs in CI
  and is **blocking**; CodeQL and OpenSSF Scorecard scan every change.
- Supply chain: GitHub Actions are pinned to commit SHAs, container base
  images to digests, and every release ships SLSA build provenance
  (`gh attestation verify <file> --repo Abolfazlrwm/Nasim`) plus PyPI
  attestations from trusted publishing.
- All external inputs are validated (Pydantic models, typed providers);
  provider failures raise typed errors instead of leaking stack traces.
- The HTTP service ships with production hardening since v0.7.0:
  per-client rate limiting (`Retry-After` on 429), request IDs for
  correlation, GZip, and defensive headers
  (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- Deployment note: the built-in rate limiter is per-instance
  in-memory. Behind a load balancer, set `NASIM_TRUST_PROXY=true` and
  make sure the proxy sets `X-Forwarded-For` correctly, or enforce
  limits at the edge as well.

## Scope and design context

- The API is **read-only**; it has no user accounts and stores no
  usage history ([PRIVACY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md)). The PWA stores preferences
  only in the browser's localStorage — nothing user-owned reaches the
  server. Attack-surface focus: the HTTP service itself (DoS
  resilience, input validation, header handling) and the PWA's
  client-side storage.
- Upstream data comes from **Open-Meteo** over HTTPS; the bundled city
  and poetry datasets are validated at import time.
- Out of scope: the docs site (static GitHub Pages) and third-party
  availability of PyPI/GitHub.
