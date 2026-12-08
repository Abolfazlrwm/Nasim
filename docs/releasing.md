# Releasing NASIM

This is the maintainer's runbook: how versions move, how a release is cut,
how PyPI publishing is set up once, and how to verify or repair a release.

## Versions

- The **repository release** (`vX.Y.Z` tag, GitHub release, `CHANGELOG.md`
  section) follows the version in the root `pyproject.toml`.
- Each **Python distribution** keeps its own SemVer version in
  `packages/<name>/pyproject.toml` and only moves when that package changes.
  "Changes" means anything in its sdist or wheel, including its tests and
  README: PyPI never replaces a published file, so changed contents need a
  new version. `scripts/check_published.py` compares the built files with
  PyPI; CI warns and the release workflow refuses a release that forgets a
  bump. Its module `__version__` must match; tests enforce it.
- `nasim-api`, `nasim-mcp` and `nasim-tgbot` require the **current
  `nasim-core` minor series** (`nasim-core>=X.Y.Z` with the same `X.Y`);
  the packaging tests fail when the floor lags behind.
- `CHANGELOG.md` needs a `## [X.Y.Z] - YYYY-MM-DD` section that matches the
  tag; `scripts/release_notes.py` refuses to release without it.

## Cut a release

1. On a branch, bump the root version and `extension/manifest.json` (they
   must match), bump the packages that changed (pyproject and module
   `__version__`), update the `nasim-core` floors if its minor version
   moved, run `uv lock`, and move the `Unreleased` notes into the new
   changelog section.
2. Run the local gates:

    ```sh
    uv run ruff check . && uv run ruff format --check . && uv run mypy
    uv run pytest
    python -m unittest discover -s scripts/packaging_tests
    uv build --all-packages --out-dir dist
    uv run --no-project --with trove-classifiers python scripts/verify_distributions.py dist
    python scripts/check_published.py dist   # no "conflict": every changed package was bumped
    ```

3. Open a pull request and merge it once CI, CodeQL and (for UI or data
   changes) the companion builds are green.
4. Tag the merge commit and push the tag:

    ```sh
    git switch main && git pull --ff-only
    git tag -a vX.Y.Z -m "NASIM vX.Y.Z"
    git push origin vX.Y.Z
    ```

The [Release workflow](https://github.com/Abolfazlrwm/Nasim/actions/workflows/release.yml)
then:

1. checks the tag against the version and changelog;
2. builds every sdist and wheel once, runs `twine check --strict`, refuses
   any file whose version PyPI already has with different contents
   (`scripts/check_published.py`), and installs the wheels into a clean
   environment (`scripts/verify_distributions.py`);
3. writes a CycloneDX SBOM of the locked runtime dependencies;
4. records SLSA build provenance for every file
   (`actions/attest-build-provenance`);
5. creates the GitHub release with the distributions, the SBOM and the
   signed provenance bundle (`nasim-vX.Y.Z.intoto.jsonl`);
6. publishes to PyPI, one job per package, when publishing is enabled
   (below). Each job waits for approval in its `pypi-<package>` environment.

## One-time PyPI setup

> **Status:** completed on 2026-12-07. All five projects have an active
> trusted publisher, `v1.12.0` is on PyPI, and `ENABLE_PYPI_PUBLISH` is
> `true`, so new tags publish after the environment approval. The steps
> below remain the reference for adding a new package.

Publishing uses [trusted publishing](https://docs.pypi.org/trusted-publishers/):
PyPI trusts this repository's `release.yml` workflow, so no API token is
stored anywhere. The GitHub side already exists: five environments named
`pypi-nasim-core`, `pypi-nasim-api`, `pypi-nasim-mcp`, `pypi-nasim-client`
and `pypi-nasim-tgbot`, each restricted to `v*` tags and `main` and requiring
the maintainer's approval.

PyPI accepts at most three *pending* publishers per account at a time, so the
first release takes two rounds.

1. Create a PyPI account, verify the e-mail address and enable two-factor
   authentication.
2. Open <https://pypi.org/manage/account/publishing/>, choose **GitHub**,
   and add a pending publisher for the first three projects:

    | PyPI Project Name | Owner | Repository name | Workflow name | Environment name |
    | --- | --- | --- | --- | --- |
    | `nasim-core` | `Abolfazlrwm` | `Nasim` | `release.yml` | `pypi-nasim-core` |
    | `nasim-api` | `Abolfazlrwm` | `Nasim` | `release.yml` | `pypi-nasim-api` |
    | `nasim-mcp` | `Abolfazlrwm` | `Nasim` | `release.yml` | `pypi-nasim-mcp` |

3. On GitHub, open **Actions → Release → Run workflow**, keep the branch on
   `main`, enter the release tag (for example `v1.11.1`), tick
   **Upload the distributions to PyPI**, and run it. When the run pauses,
   choose **Review deployments**, select the environments and approve. The
   three configured packages are published; `nasim-client` and
   `nasim-tgbot` fail with `invalid-pending-publisher`, which is expected.
4. Back on PyPI, add the remaining two pending publishers:

    | PyPI Project Name | Owner | Repository name | Workflow name | Environment name |
    | --- | --- | --- | --- | --- |
    | `nasim-client` | `Abolfazlrwm` | `Nasim` | `release.yml` | `pypi-nasim-client` |
    | `nasim-tgbot` | `Abolfazlrwm` | `Nasim` | `release.yml` | `pypi-nasim-tgbot` |

5. On the same workflow run, choose **Re-run failed jobs** and approve again.
6. To publish future tags automatically (still behind the approval), add the
   repository variable `ENABLE_PYPI_PUBLISH` with the value `true` under
   **Settings → Secrets and variables → Actions → Variables**.

A pending publisher does not reserve a name: register and publish in the same
sitting. Without the variable, tags still produce a complete GitHub release
and nothing is uploaded to PyPI.

## Verify a release

```sh
gh release download vX.Y.Z --repo Abolfazlrwm/Nasim --pattern "*.whl"
gh attestation verify nasim_core-*.whl --repo Abolfazlrwm/Nasim
python -m venv /tmp/check && /tmp/check/bin/pip install nasim-core
```

On PyPI, each file uploaded by the workflow shows its provenance (a PEP 740
attestation that names this repository and workflow).

### Rebuild a release yourself

The builds are reproducible: hatchling writes fixed timestamps and a stable
file order, and CI builds everything twice and compares the bytes. Rebuilding
a tag therefore reproduces the files on PyPI:

```sh
git switch --detach vX.Y.Z
uv build --all-packages --out-dir /tmp/rebuild
python scripts/check_published.py /tmp/rebuild   # every file: "published"
```

Sdists match PyPI byte for byte on any system; a wheel built on Windows or
macOS differs only in the zip "made by" field, which the script ignores after
comparing every entry's contents, mode and timestamp.

> **Known exception, v1.12.1.** That release kept the versions of
> `nasim-core` 0.10.1, `nasim-mcp` 0.8.1, `nasim-client` 0.4.1 and
> `nasim-tgbot` 0.3.0 although their READMEs had changed. PyPI kept the
> files from the first upload (built from `v1.12.0`), while the GitHub
> release of v1.12.1 carries rebuilt files with the same names. Both sets are
> attested by this repository's workflow; install from PyPI, or rebuild
> `v1.12.0` to reproduce those four packages. The release gate above now
> prevents this.

## When something goes wrong

- **A publish job failed** (network, approval timeout, a missing publisher):
  fix the cause and use **Re-run failed jobs**. Uploads use
  `skip-existing`, so files that already reached PyPI are not sent twice.
- **A broken version reached PyPI:** PyPI never accepts the same file name
  twice, so do not delete and re-upload. [Yank](https://docs.pypi.org/project-management/yanking/)
  the version on PyPI and release a fixed patch version.
- **The release notes were wrong:** edit the GitHub release text; the tag and
  files stay as they are.

## Notes for users

The distributions install the import packages `nasim`, `nasim_api`,
`nasim_mcp`, `nasim_client` and `nasim_tgbot`. The unrelated PyPI project
`nasim` (a network attack simulator) also installs a top-level `nasim`
package, so the two cannot share an environment.
