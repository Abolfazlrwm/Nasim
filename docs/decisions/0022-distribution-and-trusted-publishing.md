# ADR 0022 — Distribution integrity and trusted publishing

- Status: accepted
- Date: 2026-12-07
- Scope: the five Python distributions, CI, `release.yml`
  (supersedes the publishing steps of ADR 0009)

## Context

ADR 0009 made PyPI publication an opt-in flip, but nothing verified what a
PyPI user would actually receive. A production-readiness review of the built
wheels and sdists found real defects:

- a clean `pip install nasim-core` on Windows failed at import with
  `ZoneInfoNotFoundError: Asia/Tehran`, because `tzdata` only arrived
  through a development dependency;
- the wheels declared plain `MIT` although they bundle GPL-3.0 directory
  data, CC BY 4.0 GeoNames points and OFL fonts, and shipped no license files;
- `nasim-tgbot` still used a `uv_build<0.10` backend that no longer matched
  the toolchain, and its sdist leaked a `pyproject.toml.orig`;
- package pages linked to repository-relative paths that break on PyPI and
  described an older product (211 cities, 17 MCP tools);
- two packages claimed Python 3.12+ without a reason, while the full suite
  passes on 3.11.

PyPI also constrains trusted publishing for monorepos: a pending publisher
must be unique per (owner, repository, workflow, environment), and an account
may hold at most three pending publishers at once.

## Decision

1. **Metadata tells the truth about the wheel.** PEP 639 SPDX expressions
   cover bundled data (`nasim-core`: `MIT AND CC-BY-4.0 AND GPL-3.0-only`,
   `nasim-api`: adds `OFL-1.1`), the matching license files ship in
   `.dist-info/licenses/`, and the root `LICENSE` is the plain MIT text so
   GitHub detects it. Third-party terms live in `NOTICE.md`.
2. **One build backend, one support policy.** Every package builds with
   hatchling, sdists carry only `src/`, `tests/`, README, license and
   metadata, and every package supports Python 3.11+. CI runs the suite on
   3.11 to 3.14 and on Windows.
3. **Artifacts are tested as artifacts.** `scripts/verify_distributions.py`
   inspects every archive and installs the wheels with plain `pip` into an
   empty environment, then imports them, checks versions, bundled data,
   console scripts and the API's `[bot]` extra. CI runs it on Linux and
   Windows for every pull request; the release workflow runs it again on the
   exact files it publishes.
4. **Documentation is executable.** README examples run in the test suite
   (offline; live calls are opt-in integration tests), every API setting and
   every MCP tool must be documented, and documented `uvicorn` targets must
   import.
5. **Releases are attestable.** The release workflow builds once, records
   SLSA build provenance for every file, attaches a CycloneDX SBOM to the
   GitHub release, and publishes with trusted publishing. PyPI receives
   PEP 740 attestations from the publish action.
6. **One environment per package.** `pypi-<package>` environments, each
   restricted to `v*` tags and `main` and gated by maintainer approval, give
   every job a token that can upload only its own project and make the
   pending-publisher bootstrap possible without API tokens (two rounds of at
   most three). `skip-existing` keeps re-runs and unchanged packages safe.

## Consequences

- Publishing remains a maintainer decision: until the PyPI publishers exist
  and a run is approved, a tag produces only the GitHub release.
- A release with a broken wheel cannot reach PyPI without first failing the
  same clean-install check that CI runs on every pull request.
- New bundled data must update the license expression, the license files and
  `NOTICE.md`; the packaging tests check that declared files exist.
- The steps for maintainers are in [Releasing](../releasing.md).
