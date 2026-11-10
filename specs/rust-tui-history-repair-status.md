# Historical TUI transcript repair — HR1–4 accepted

11 ноября 2026. Authoritative implementation: rust-continuation,
`rust/target/continuation-worktree`. This accepts the declared text-only
historical-profile repair, not the full Rust migration.

GET message history reconciles native committed sequence with validated preserved
assistant IDs. Missing users are reconstructed without rewriting native data or
sidecars and without provider calls. Asc/desc/default-desc order is retained.
Existing user/admission times are preserved; otherwise stable display time derives
from the following assistant or session, and is not claimed as exact admission time.
Missing or contradictory assistant identity produces sanitized503, never guessed IDs.

## Evidence

- Full current TUI+repair corpus:13/13,253.434s on dev binary.
- Historical→current compatibility on release:3/3,69.802s.
- Build/fmt/all-target Clippy -D warnings passed; canonical Bun check35/35.
- Read-only production review and affected tester-correction review: CLEAR.
- Historical executable SHA256: `27224934c0121dc2be2748cad36b602c703f87b43c19d6cb20d9d1d906aef16f`.
- Current release SHA256: `3b1847694193e926c91947ba85ad37d99af93b4e3a1fd11c902dd84b16deedc7`.

Tests use real historical/current executables and public HTTP/JSONL, synthetic
credentials and loopback provider only. Repeated identical assistant text, preserved
IDs across restart, timestamp fallback and explicit unsafe-history503 are covered.
The initial run had two test errors; only corrected runs qualify. A nonfatal
HTTP-forwarder teardown traceback occurred in the full TUI run; unittest ended OK.

Frozen binary/source hashes and logs: main workspace
`rust/target/qualification/tui-history-repair-final/qualification.json`,
`rust/target/qualification/rust-tui-hr-full.log`,
`rust/target/qualification/rust-tui-hr-release-tests.log`.
Historical executable is coordinator-supplied, not a fake server.

## Remaining boundaries

No general crash reconciliation, tool-history conversion, pagination/import or
product database migration is accepted here. A native assistant lacking its old
public identity still requires explicit handling rather than automatic rekeying.
Current TUI MVP remains accepted. Full M0–M8 obligations stay open.
