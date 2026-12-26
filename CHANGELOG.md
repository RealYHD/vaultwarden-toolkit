# Changelog

All notable changes to this project are documented in this file.

The format is based [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-26

### Added

- Initial formalized release of the host-side Vaultwarden toolkit.
- `vault-bw` — headless Bitwarden CLI wrapper: automatic API-key login via PTY
  and automatic vault unlock; never prints secret values.
- `vault-get <relative-path>` — fetch an item's notes (the secret value) by vault
  item name; exits 1 when not found.
- `vw-rotate` — rotate a Vaultwarden API key through
  `POST /api/accounts/rotate-api-key`; updates the credentials JSON and
  (when present) `BW_CLIENTSECRET` in the Hermes env file together, aborting
  loudly before any mutation on mismatch; `--dry-run` validates without mutating.
- Entry points install as `vault-bw`, `vault-get`, `vw-rotate` on PATH.
- Unit tests (frozen crypto vectors, mocked selector logic, CLI surface) and a
  live-vault integration test gated behind `VW_TOOLKIT_LIVE=1` that asserts
  only booleans and lengths — never secret values.

[0.1.0]: https://github.com/RealYHD/vaultwarden-toolkit/releases/tag/v0.1.0
