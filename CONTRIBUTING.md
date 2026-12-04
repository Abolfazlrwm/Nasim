# Contributing to NASIM (نسیم)

به پروژه‌ی نسیم علاقه نشان دادید — خوش آمدید! This document covers
everything you need to build, test and ship changes. فارسی یا انگلیسی،
هرکدام راحت‌ترید؛ در PR هر دو پذیرفته می‌شود.

## Development setup

```bash
git clone https://github.com/Abolfazlrwm/Nasim && cd Nasim
uv sync                        # workspace: core + mcp + api + dev tools
uv run pytest                  # offline test suite
uv run uvicorn nasim_api.app:app --reload   # PWA at :8000, API docs at :8000/docs
```

- Python **3.11+**, [uv](https://docs.astral.sh/uv/) as the package
  manager, no Node/build step for the PWA (vanilla HTML/CSS/JS in
  `packages/api/src/nasim_api/frontend/`).
- The workspace has three packages: `nasim-core` (library + datasets),
  `nasim-mcp` (MCP server), `nasim-api` (FastAPI service + PWA).
- Live Open-Meteo checks are opt-in and never run in CI:
  `uv run pytest -m integration`.

## Quality gates (all must pass — CI enforces them)

```bash
uv run pytest --cov=nasim --cov=nasim_mcp --cov=nasim_api --cov-fail-under=85
uv run mypy                    # strict
uv run ruff check .            # lint
uv run ruff format --check .   # formatting
uv run pip-audit --skip-editable
uv run mkdocs build --strict
```

## Ground rules

1. **Persian-first**: user-facing strings (labels, messages, hints,
   docs) are Persian; API values keep stable machine codes.
2. **Honest labeling**: every data output carries its truth — e.g.
   AQI is «برآورد مدل، نه ایستگاه زمینی». Never present an estimate as
   a measurement.
3. **Privacy-first**: read-only, no accounts, no usage history
   ([PRIVACY.md](PRIVACY.md)). PRs that add server-side user data
   storage need an ADR first and will be scrutinized.
4. **Offline tests**: unit tests never touch the network; inject fake
   providers via FastAPI `dependency_overrides` or core fakes.
5. **Tests travel with behavior**: a bug fix or feature without a test
   that fails without it is incomplete.
6. **Strong typing**: strict mypy; no `Any` shortcuts on new code.
7. **ADRs**: architectural decisions are recorded in
   `docs/decisions/` — follow the numbering, update the index in
   `mkdocs.yml`.

## Commit and PR conventions

- Conventional commits: `feat(api): …`, `fix(core): …`, `docs: …`,
  `test(mcp): …` (see `git log` for the existing style).
- One PR = one coherent change; fill the PR checklist template.
- Bug reports and feature requests use the issue templates; security
  issues go the private route in [SECURITY.md](SECURITY.md).

## Releasing (maintainer)

Tag `vX.Y.Z` on main → the Release workflow builds all packages,
publishes artifacts to GitHub Releases, and the Docs workflow
redes GitHub Pages. Versioning: keep the root `nasim` version in lock
step with the milestone; bump package versions individually when their
code changes.
