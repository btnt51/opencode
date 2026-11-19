# M0.52.r02 freeze confirmed TypeScript writes v1.0

Story 1-077. M0.52.r01 is accepted. Produce a frozen independently verifiable manifest for the full observed two-write seed with zero new Original executions.

- **CW01** Bind pinned baseline, accepted seed qualification, seed candidate, original WAL runtime result and accepted WAL reconciliation result by repository-relative path, SHA-256 and byte length.
- **CW02** Preserve the two ordered seed operations and complete existing write and readback receipts, response identity, measured chronology and distinct persisted events. Both operations refer to session `ses_e0c15a512ffeoipQ6O5FSmo2bj`. POST `/api/session` creates `WB initial`, status 200, followed by GET 200 and event `evt_1f3ea5b46001bfBCVSqugOeKn4`, `session.created.1` seq0. PATCH that session sets `WB committed`, status 204, followed by GET 200 and event `evt_1f3ea5caf001IeNlDhSPmtJbHi`, `session.renamed.1` seq1.
- **CW03** Bind master and portable after-write gzip plus decompressed SHA-256 and byte length. Use exact previously qualified artifacts.
- **CW04** Freeze scoped final readback ID and title. Confirm 56 rows and 25 source table definitions retained from accepted reconciliation. Exclude separately generated migration and placement effects from the user-write set.
- **CW05** Record source versus after-write backup equality of newly generated event IDs as uncaptured before backup. Transfer/readback on owned copy belongs to r03, missing-write reconciliation to r04, Rust reverse export to M7. Keep evidence classification and parent/epic acceptance false.
- **CW06** Independent verifier rejects duplicates, reordered or missing operations, corruption, drift and invalid receipts. Record immutable artifacts before/after, canonically check and independently review.

Manifest contains `schemaVersion`, `task`, `story`, `baseline`, `refs`, `sessionID`, `confirmedWrites`, `master`, `afterWriteBackup`, `expectedFinalReadback`, `scope`, `downstream`, `newOriginalExecutions`, `parentAccepted`, `epicComplete`. Coordinator owns `specs/evidence/rust-m0r2-confirmed-writes`, qualifications and tracking. Tester owns its dedicated verifier.
