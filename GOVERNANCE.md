# Governance

NASIM is a small open-source project with a single maintainer today. This
document says who decides what, how decisions are made and recorded, how
someone becomes a maintainer, and how the project keeps working if the
maintainer becomes unavailable.

## Roles

| Role | Who | Responsibilities | Repository access |
| --- | --- | --- | --- |
| **Maintainer** | Abolfazl Ranjbaran ([@Abolfazlrwm](https://github.com/Abolfazlrwm)) | Sets direction and the [roadmap](https://github.com/Abolfazlrwm/Nasim/blob/main/ROADMAP.md); reviews and merges pull requests; triages issues; handles security reports ([SECURITY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md)); cuts releases ([docs/releasing.md](https://github.com/Abolfazlrwm/Nasim/blob/main/docs/releasing.md)); enforces the [code of conduct](https://github.com/Abolfazlrwm/Nasim/blob/main/CODE_OF_CONDUCT.md) | Admin on GitHub; owner of the five PyPI projects; approver of the `pypi-*` deployment environments |
| **Reviewer** | Contributors invited by the maintainer after sustained, high-quality contributions | Review pull requests in the areas they know; their approval counts toward merging | Triage or write access; no release or settings rights |
| **Contributor** | Anyone who opens an issue or a pull request | Follow [CONTRIBUTING.md](https://github.com/Abolfazlrwm/Nasim/blob/main/CONTRIBUTING.md) and the code of conduct | Fork and pull request |

[CODEOWNERS](https://github.com/Abolfazlrwm/Nasim/blob/main/CODEOWNERS) routes every pull request to the maintainer.

## How decisions are made

- **Everyday changes** go through pull requests. A pull request merges when
  every required check is green (the `main` ruleset requires the eight CI
  jobs and an up-to-date branch, and nobody can bypass it, administrators
  included) and the maintainer, or a reviewer for their area, approves it.
- **Architecture, data and licensing decisions** are written down as
  [Architecture Decision Records](https://github.com/Abolfazlrwm/Nasim/tree/main/docs/decisions/) before or together with
  the change, so the reasoning survives the people who made it.
- **Disagreements** are discussed in the issue or pull request. The
  maintainer makes the final call and records the reason; contributors may
  ask for a decision to be revisited with new evidence.
- **Security fixes** may be prepared privately (GitHub security advisories)
  and are disclosed after a release, as described in [SECURITY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md).

## Becoming a reviewer or maintainer

Reviewers are invited after several merged, well-tested contributions and
constructive reviews. A reviewer who has shown sound judgement over time,
including on security-sensitive changes, can be invited to become a
co-maintainer. Co-maintainers must use two-factor authentication on GitHub
and PyPI. Changes to this list are made by pull request to this file.

## Access continuity

The project is designed so that losing any one person does not lose the
project:

- **No secrets in the repository.** CI and releases use no stored tokens:
  PyPI uploads use trusted publishing (OIDC), provenance is signed with
  GitHub's Sigstore identity, and the only repository variable is the
  `ENABLE_PYPI_PUBLISH` switch.
- **Everything needed to rebuild is public.** Source, history, CI
  definitions, locked dependencies and the release runbook are in this
  repository under the MIT licence; builds are reproducible
  ([docs/releasing.md](https://github.com/Abolfazlrwm/Nasim/blob/main/docs/releasing.md)), so anyone can rebuild and verify
  a release.
- **Protected history.** `main` and the `v*` release tags are protected by
  rulesets against deletion and force-pushes, so published work cannot be
  rewritten by a compromised or departing account.

**Known gap:** today one person holds admin rights on GitHub and ownership on
PyPI. Until a second maintainer is appointed, an outage of that person would
block merging and releasing, although anyone could fork and continue under
the MIT licence. Appointing a second maintainer with GitHub admin and PyPI
co-ownership is on the [roadmap](https://github.com/Abolfazlrwm/Nasim/blob/main/ROADMAP.md).

## Changes to this document

Governance changes are proposed by pull request and merged by the maintainer
after at least seven days for comments.
