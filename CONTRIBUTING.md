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
- The workspace has five Python packages: `nasim-core` (library +
  datasets), `nasim-api` (FastAPI service + PWA), `nasim-mcp` (MCP
  server), `nasim-client` (Python client) and `nasim-tgbot` (messenger
  bot). CI runs the suite on Python 3.11 to 3.14 and on Windows.
- Live Open-Meteo checks are opt-in and never run in CI:
  `uv run pytest -m integration`.

## Quality gates (all must pass — CI enforces them)

```bash
uv run pytest --cov=nasim --cov=nasim_mcp --cov=nasim_api \
  --cov=nasim_client --cov=nasim_tgbot --cov-branch --cov-fail-under=85
uv run mypy                    # strict
uv run ruff check .            # lint
uv run ruff format --check .   # formatting
python -m unittest discover -s scripts/packaging_tests   # metadata contracts
uv run --group docs mkdocs build --strict

# dependency audit of the locked runtime (what CI runs)
uv export --locked --format requirements-txt --no-dev --no-emit-workspace -o reqs.txt
uv run --no-sync pip-audit --require-hashes -r reqs.txt

# what PyPI users would install: build, then install into a clean venv
uv build --all-packages --out-dir dist
uv run --no-project --with trove-classifiers python scripts/verify_distributions.py dist
```

README examples are tests: if you change a package README, run that
package's tests.

Optional local hooks mirror the lint gates before each commit:

```bash
uvx pre-commit install          # once per clone
uvx pre-commit run --all-files  # Ruff, YAML/TOML/JSON, secrets, large files
```

GitHub Actions are pinned to full commit SHAs with the version in a
comment (`uses: owner/action@<sha> # v1.2.3`). Keep that form when you
add an action; Dependabot updates both together.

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

## Coding standards

The standards are enforced by tools, so a review never argues about style:

- **Python:** [PEP 8](https://peps.python.org/pep-0008/) as implemented by
  Ruff (`ruff check`, `ruff format`, line length 100, rules configured in
  `pyproject.toml`; bare `except` is rejected) and strict mypy, so every
  function is fully typed. Failures surface as typed exceptions or structured
  error responses, never as swallowed errors.
- **JavaScript:** dependency-free ES modules, `"use strict"`, DOM built with
  `createElement`/`textContent` (HTML and code sinks are rejected by
  `scripts/packaging_tests/test_web_sinks.py`).
- **Workflows:** actions pinned to commit SHAs, explicit least-privilege
  `permissions` (`scripts/packaging_tests/test_workflows.py`).
- **Security:** follow the rules in [SECURITY.md](SECURITY.md) and the
  [security assurance case](docs/security-assurance.md); compare secrets
  with `secrets.compare_digest`, bind SQL parameters, never build URLs from
  user input.

## Test policy

- Every new feature and every bug fix comes with automated tests in the same
  pull request; a bug fix includes a regression test that fails without it.
- Tests are offline and deterministic: inject fakes instead of calling the
  network, and never depend on wall-clock timing margins that a slow runner
  can miss.
- The CI coverage floor (85% of lines and branches) must not go down; keep
  new code at least as well covered as its surroundings.
- Do not delete or skip a legitimate test to make a change pass.

## Commit and PR conventions

- Contributions are accepted under the project's [MIT licence](LICENSE)
  (inbound = outbound): by opening a pull request you confirm that you may
  submit the work under that licence.

- Conventional commits: `feat(api): …`, `fix(core): …`, `docs: …`,
  `test(mcp): …` (see `git log` for the existing style).
- One PR = one coherent change; fill the PR checklist template.
- Bug reports and feature requests use the issue forms; security
  issues go the private route in [SECURITY.md](SECURITY.md).
- Everyone follows the [Code of Conduct](CODE_OF_CONDUCT.md); how
  decisions are made is described in [GOVERNANCE.md](GOVERNANCE.md).

## Releasing (maintainer)

Tag `vX.Y.Z` on `main`: the Release workflow verifies, attests and
attaches the distributions to the GitHub release and, once enabled,
publishes them to PyPI with trusted publishing. Keep the root `nasim`
version in step with the milestone and bump package versions only when
their code changes. The full runbook, including the one-time PyPI setup,
is in [docs/releasing.md](docs/releasing.md).
