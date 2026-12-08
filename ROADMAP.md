# Roadmap

This is the direction for the next releases, not a promise of dates. Items
move when contributors, time or user feedback change priorities; the
[changelog](https://github.com/Abolfazlrwm/Nasim/blob/main/CHANGELOG.md) records what actually shipped. Suggestions are
welcome as [feature requests](https://github.com/Abolfazlrwm/Nasim/issues/new/choose).

## Next (1.13)

- **Signed native companion builds.** Android, Windows and iOS builds are
  unsigned evaluation previews today ([SECURITY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/SECURITY.md)). Sign them
  in CI with keys that never leave the CI secret store, and publish checksums
  next to the signatures.
- **A second maintainer.** Appoint a co-maintainer with GitHub admin and PyPI
  co-ownership to close the access-continuity gap described in
  [GOVERNANCE.md](https://github.com/Abolfazlrwm/Nasim/blob/main/GOVERNANCE.md).
- **OpenSSF Best Practices silver.** Keep `.bestpractices.json` current and
  close the remaining silver criteria (continuity and signed native builds).

## Later

- **Multi-host quotas.** The optional SQLite counters are correct on one host
  only, a boundary recorded in ADR 0020 and the
  [worker deployment guide](https://github.com/Abolfazlrwm/Nasim/blob/main/docs/deploy-workers.md). Evaluate a shared
  backend for deployments with several hosts and record the decision in a
  new ADR.
- **Fuzzing for parsers that face untrusted input** (Persian text
  normalisation, query parsing, Telegram Mini App init data).
- **Accessibility audit of the companion** with screen readers on Android and
  iOS, recorded as an ADR with the fixes.

## Not planned

- Server-side storage of user accounts or usage history in the public API.
  Optional sync stays in the user's own Supabase project
  ([PRIVACY.md](https://github.com/Abolfazlrwm/Nasim/blob/main/PRIVACY.md), [ADR 0014](https://github.com/Abolfazlrwm/Nasim/blob/main/docs/decisions/0014-accounts.md)).
- Presenting model estimates as ground-station measurements.
