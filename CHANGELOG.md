# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0-alpha] — 2026-11-30

### Added
- `max_gap_minutes` in cook files and `--max-gap` on `certify`: a gap between readings longer than the logging interval breaks the hold and is listed as an evidence gap. Without it there is no PASS: the verdict is `UNPROVEN` (exit 1).
- `certify <ledger.json>` command: HACCP verdict from a stored ledger, `REFUSED` if the hash chain fails or timestamps go backwards.
- `examples/cook-sparse.json` (the old four-reading example, now correctly a FAIL with two 45-minute gaps).
- Seeded tamper tests: 1,100 trials of edit, delete-from-middle, insert and reorder, all caught by
  `verify`; the 500 that also run through `certify` are all refused.
- `certify --expect-head <hash>` and a head hash printed by `log`: anchoring the head is what catches
  a ledger that was edited and re-chained, or truncated — the unkeyed chain alone cannot.

### Changed
- `examples/cook.json` now logs every 5 minutes with `max_gap_minutes: 10`, so its PASS is provable.

### Security
- Non-finite values are refused. JSON parsers accept `NaN`, every comparison with it is false, so a
  NaN timestamp skipped both the ordering and the gap checks and earned a PASS. Readings must now be
  finite numbers; `--hold`/`--max-gap` must be finite and > 0; an empty ledger is REFUSED. Found in
  the 2026-11-30 two-agent audit.

### Fixed
- Malformed input exits 2 with a message instead of a traceback (exit 1 means fail/refused).
- An integer too large for a float is refused instead of crashing; `verify` on an empty ledger
  fails ("nothing to verify") instead of reporting "chain intact".
- Docs no longer say the chain alone proves a log wasn't altered: in-place edits yes; re-chained or
  truncated ledgers only against an anchored head.

## [0.1.0-alpha]

### Added
- Initial pre-alpha release. The README status table is the authoritative list of what works,
  what is heuristic, and what is not built.
