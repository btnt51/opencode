# Fixture privacy and completeness implementation brief v1.0

M0.49.r04, story 1-045. Sources: rust-atomic-plan-m0-m4.md, rust-migration-tasks.md, accepted r01/r02/r03 qualifications.

- **PR01.** Reconcile exactly 117 unique immutable masters and SHA-256, current48, historical57, bridge10, next2. Exclude empty initial state. Bind each ID to its accepted r01 outcome, r02 recipe and receipt, and r03 recipe and receipt.
- **PR02.** Account for sessions, messages, relations, order and 97 applicable versus 20 absent event stores. Account for instructions55, KV25 including 20 modern and 5 historical writer-absent, claim fields29, resume14, plus background jobs and explicit applicability. Accepted independent derivative recipes form a bundle without representing a merged database.
- **PR03.** Verify all actual master rows/columns against frozen, independent synthetic seeds and journal metadata, including empty credential/account/share tables when present. Give every added/updated derivative field an exact synthetic origin and classify potentially sensitive fields. Unknown content blocks acceptance. A regex cannot establish provenance.
- **PR04.** Preserve 101 successful readbacks and 16 expected rejections on prior input hashes; keep the r02 native observation scoped to its selected case and r03 at storage level. No new Original application runs or broader runtime claims.
- **PR05.** Bind all dependencies by SHA-256 and resolvable JSON pointer, access original SQLite masters read-only, repeat their hash sweep. A new receipt reports coverage, findings, limits and actual tests.
- **PR06.** Independent test, reviewer, canonical and diff checks; coordinator owns ledger and final qualification.

Key inputs under specs/evidence are rust-m0r1-source-schema-fixtures/readback27-corpus.json and phase-a/fixture-specifications-draft.json, rust-m0r2-fixture-order/derivations.json and actual verification, rust-m0r3-fixture-state/catalog.json and actual verification. Originals and accepted artifacts are immutable. New implementation artifacts belong only in specs/evidence/rust-m0r4-fixture-reconciliation/ and specs/rust-m0r4-fixture-reconciliation-reference.md.

## Operation supplement v1.1

The hash-bound manifest provides checkout-relative refs. Every reference has path, sha256 and pointer; opaque files use empty pointers. The separately frozen oracle exposes version, task and keyed cases. Compare shared fields independently from candidate-only metadata. Four masters include an empty SQLite-generated sqlite_sequence table. Fourteen claim values have resume_attempts. Keep acceptance and scope identical to PR01–06.

## Operation supplement v1.2

The five required acceptance links form a subset of the binding namespace. All supplied rows also include endpoint, journal and seed provenance links. Validate every link independently. Journal binding selects the shared envelope at /envelopes/0. The two Next cases lack a journal table by their own frozen inventories.
