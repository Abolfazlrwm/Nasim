# Security assurance case

This page argues, with evidence, why NASIM's security requirements are met:
what is protected, from whom, where the trust boundaries are, which design
principles are applied, how common weaknesses are countered, and what
remains a known risk. Vulnerability reporting and supported versions are in
[SECURITY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md).

## Security requirements

1. The public API never stores accounts, usage history or chat transcripts,
   and never returns another user's data
   ([PRIVACY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md)).
2. Operator-only and bot endpoints accept only callers that present the
   configured secret.
3. Untrusted input (query strings, request bodies, webhook payloads, Mini App
   init data, upstream API responses) cannot crash the service, exhaust it,
   or inject markup or code into the web app.
4. Provider keys and bot tokens stay on the server; errors do not leak them or
   stack traces.
5. What users install (PyPI packages, release files, container image) is
   exactly what this repository's CI built from a reviewed commit.

## Trust boundaries

| Boundary | Untrusted side | Controls |
| --- | --- | --- |
| Internet → HTTP API | Any client | Pydantic validation with length limits; request-body cap (256 KiB by default); per-client sliding-window rate limit with `Retry-After`; GET-only CORS without credentials; defensive headers; typed Persian error bodies without internals |
| Internet → operator routes (`/internal/*`) | Any client | Disabled unless `NASIM_ADMIN_TOKEN` is set; `X-Admin-Token` compared with `secrets.compare_digest` |
| Messenger → bot webhook | Anyone who learns the URL | Path secret and `X-Telegram-Bot-Api-Secret-Token`, both compared in constant time |
| Mini App → API | The user's Telegram client | `initData` HMAC verified with `hmac.compare_digest`; `auth_date` older than one day is rejected (replay) |
| API → upstream services | Open-Meteo, Gemini, OpenRouter, Ollama, Telegram | Fixed HTTPS base URLs or operator configuration; user input only becomes query parameters, never a host or URL (no SSRF); responses parsed into typed models; failures become typed errors |
| Browser → web app | API data, city names, model answers | Views built with `createElement`/`textContent`; no HTML or code sinks in shipped code (enforced by a test) |
| Contributor → `main` | Any pull request | Ruleset: required CI, up-to-date branch, no force-push or deletion, no bypass for anyone |
| CI → users | The build environment | Actions pinned by SHA, least-privilege tokens, no stored secrets, trusted publishing, SLSA provenance, reproducible builds, publish gate against re-versioned files |

## Secure design principles applied

- **Economy of mechanism:** a read-only, accountless API has no sessions,
  passwords or user tables to protect. Optional accounts live in the user's
  own Supabase project behind row-level security ([ADR 0014](decisions/0014-accounts.md)).
- **Fail-safe defaults:** operator routes, bot and chat are off until
  configured, and answer with a structured "disabled" error instead of
  pretending to work; chat answers 503 without a provider key.
- **Complete mediation:** every operator and webhook request is checked;
  nothing is cached per caller.
- **Least privilege:** each workflow declares minimal `permissions`; each
  PyPI package has its own environment and trusted publisher that can upload
  only that package.
- **Separation of privilege:** releases need a tag on a protected branch,
  a green build and a manual approval per PyPI environment.
- **Open design:** everything, including this document and the CI that
  enforces it, is public; no security relies on secrecy of the code.
- **Psychological acceptability:** the web app works without an account;
  security controls do not add steps for ordinary use.

## Common weaknesses and how they are countered

| Weakness (CWE) | Status in NASIM | Evidence |
| --- | --- | --- |
| XSS (CWE-79) | DOM built without HTML parsing; no `innerHTML`, `eval` or similar in shipped code | `scripts/packaging_tests/test_web_sinks.py`; CodeQL `javascript-typescript` |
| SQL injection (CWE-89) | Only the optional shared counters use SQL (SQLite), always with bound parameters | `packages/core/tests/test_sqlite_quota.py`, `packages/api/tests/test_shared_limiter.py`; CodeQL `python` |
| SSRF (CWE-918) | Outbound hosts are constants or operator settings | provider modules under `packages/core/src/nasim/` |
| Improper authentication / timing (CWE-287, CWE-208) | Secrets compared in constant time; Mini App HMAC and freshness checked | `packages/tgbot/tests/test_webhook_miniapp.py`, `packages/api/tests/test_internal_dashboard.py` |
| Uncontrolled resource consumption (CWE-400) | Rate limit, body-size cap, chat quotas and global daily budget | `packages/api/tests/test_hardening.py`, `packages/api/tests/test_chat_api.py` |
| Information exposure (CWE-209) | Typed error bodies; details go to logs, with request IDs for correlation | `packages/api/tests/test_hardening.py` |
| Hard-coded credentials (CWE-798) | None in the repository; settings come from the environment; secret scanning and push protection are on | GitHub secret scanning; `.pre-commit-config.yaml` private-key hook |
| Vulnerable dependencies (CWE-1395) | Hash-pinned lock audited in CI; Dependabot alerts, security updates and monthly version updates | `pip-audit` job in `.github/workflows/ci.yml`; `.github/dependabot.yml` |
| Supply-chain tampering | SHA-pinned actions, digest-pinned images, provenance, reproducible builds | `scripts/packaging_tests/test_workflows.py`; [Releasing](releasing.md) |

## Continuous verification

Every pull request runs Ruff, strict mypy, about 600 tests with a
line-and-branch coverage floor of 85% (currently about 93%), JavaScript and
Deno contract tests, the production container, CodeQL for Python,
JavaScript and workflows, and a dependency audit. OpenSSF Scorecard grades
the repository weekly.

## Residual risks

- **Single maintainer.** Review and release depend on one person
  ([GOVERNANCE.md](https://github.com/Abolfazlrwm/Nasim/blob/main/GOVERNANCE.md)).
- **Per-instance limits.** The in-memory rate limiter and quotas apply per
  process; deployments behind a load balancer must also limit at the edge
  ([worker deployment](deploy-workers.md)).
- **Unsigned native builds.** Android, Windows and iOS companion builds are
  evaluation previews without code signing; verify their SHA-256 checksums.
- **Third-party models.** Chat answers come from external or local language
  models and can be wrong; they are labelled with their provider and never
  presented as facts about the weather.
- **No fuzzing yet** for text normalisation and query parsing; listed on the
  [roadmap](https://github.com/Abolfazlrwm/Nasim/blob/main/ROADMAP.md).
