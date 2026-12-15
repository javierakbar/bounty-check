# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and the project uses [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-16

### Added

- Initial release.
- Program vetting checks: submission fee must be $0, blocked payout
  methods (PayPal by default), configurable reward floor (default $20),
  KYC flagging with an optional hard filter, known-issues warning, and
  payout-evidence scoring. Unknown fields warn and cost points.
- JSON input file (list form or `{"programs": [...]}`) and single-program
  command-line mode.
- Table output with per-program explanations, plus `--json` machine output
  and `--eligible-only` filtering.
- Example data and a dependency-free unit test suite.
