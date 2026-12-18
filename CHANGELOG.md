# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-19

### Added

- `Quote` model with ocean freight, per-code surcharges (EFS/EBS/EPR/CAF
  etc. as separate lines), local charges, seal charge, demurrage and
  detention free days, validity date, transit time, cargo-acceptance
  flag and currency.
- Total cost per container, expiry and usability checks.
- `compare_quotes` ranking: cheapest usable (valid + accepted) first,
  then unusable quotes with reasons; mixed-currency warning.
- Ranked plain-text table with a per-quote charge breakdown.
- `freight-quotes` CLI reading a JSON file, with `--as-of` and `--json`.
- Examples and a pytest test suite.
