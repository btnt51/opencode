# Public confirmed TypeScript writes verifier v1.0

Story 1-077 / M0.52.r02. Plan first. Own only `rust/e2e/tests/confirmed-writes/verify.py`. Coordinator runs `python3 -B tests/confirmed-writes/verify.py --manifest <absolute path> --output <fresh absolute path>` from `rust/e2e`. Exit 0 only if all checks pass. Output JSON contains status, requirement results and input identities before/after. Use Python standard library. Treat SQLite and gzip as opaque bytes, decompress in memory solely for hash and length.

Only approved evidence inputs are the supplied manifest, referenced master and gzip, and the exact published JSON receipts below.

- `specs/rust-m0r1-rollback-seed-qualification.json`
- `specs/evidence/rust-m0r1-rollback-seed/candidate.json`
- `specs/evidence/rust-m0r1-wal-backup/runtime-attempt2/result.json`
- `specs/evidence/rust-m0r3-wal-reconcile/result-attempt2.json`

**CW01** Manifest schemaVersion 1, task M0.52.r02, story 1-077, baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. `refs` has exactly those four JSON paths with their SHA-256 and byte lengths. Seed qualification is accepted. Paths resolve relative to repo root.

**CW02** `confirmedWrites` is exactly TS-CREATE then TS-RENAME, both for `ses_e0c15a512ffeoipQ6O5FSmo2bj`. Create POST `/api/session` status 200 title `WB initial`, rename PATCH `/api/session/{same-ID}` status 204 title `WB committed`. Both readbacks status 200 with matching ID/title. Complete operation and receipt objects equal seed candidate `operations`. Submission <= completion and create <= initial readback <= rename <= final readback. Ordered event tuples `(evt_1f3ea5b46001bfBCVSqugOeKn4, session.created.1, 0)`, `(evt_1f3ea5caf001IeNlDhSPmtJbHi, session.renamed.1, 1)`.

**CW03** `master` 315392 bytes/SHA `ffaf61692c4c1ba23b785f467d911c56700374aecb31e8192137705e82f7f36d`. `afterWriteBackup.gzip` 8366 bytes/SHA `c19957aa95a36792769e87874cd241adec5943988edde44c591efa9bdb4094fb`. Decompressed 315392 bytes/SHA `92227a2b3487ec9898cac745d775435d600e805ee02488ca76af8382810822e7`. References have keys path, sha256, bytes. Backup raw keys rawBytes and rawSHA256.

**CW04** `expectedFinalReadback` equals same session ID and `WB committed`. Published reconciliation confirms 56 preserved rows, 25 definitions and exact ordered events.

**CW05** Presence of scope and provenance for each claim, uncaptured pre-backup generated event identities, downstream transfer/reconciliation, Rust reverse export remains M7. `newOriginalExecutions` 0, `parentAccepted` false, `epicComplete` false.

**CW06** Inputs unchanged. Missing files, malformed/badly bound artifact, duplicate/missing/reordered operations, inconsistent receipt and corrupt gzip fail. Keep output free of private tracebacks. Tester syntax-only after plan approval.
