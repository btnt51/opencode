# Fixture privacy and completeness public test brief v1.0

Story 1-045, PR01–06. Return test plan before work. Use only explicitly authorized public manifest, candidate, frozen oracle and SQLite masters.

- **PR01.** Require 117 unique IDs, current48, historical57, bridge10, next2, with immutable master path/digest and exactly three accepted input sections each. Fail on missing, duplicated or unexpected IDs.
- **PR02.** Check sections and applicability per ID against frozen expectations; events97/absent20, instructions55, KV25, modern writer20/historical writer-absent5, claim fields29, resume14. Required absent capabilities have an explicit reason. Recipes form a bundle of separate derivatives.
- **PR03.** Open masters with SQLite URI mode=ro. Assert all user tables, rows and columns match independently frozen synthetic records and journal metadata, including the absence of unexpected values from otherwise empty tables. Compare derivatives field for field with exact source-bound synthetic expectations. Report only ID and field for unknown content.
- **PR04.** Preserve 101 positive readbacks and 16 expected rejections. New proof cannot widen earlier evidence. One exact derivative received native r02 execution; r03 remains structural.
- **PR05.** Verify every binding SHA-256 and JSON pointer, then repeat the master SHA sweep. Write report with per-case status, counts and findings.
- **PR06.** Test-only ownership rust/e2e/tests/fixture-reconciliation. Run with Python stdlib from rust/e2e: python3 -B tests/fixture-reconciliation/test_reconciliation.py --manifest <approved> --report <owned>. No application execution, production inspection or private evidence. Stop at the first required failure.

## Public operation supplement v1.1

The approved manifest supplies version, task, candidate, oracle, dependencies and counts. Its parent at depth three is the checkout root. Every reference supplies a checkout-relative path, SHA-256 and RFC 6901 pointer. Decode only the candidate, oracle and authorized public JSON pointers. SQLite and generator bindings with empty pointers are whole-file hashes. Open declared masters as immutable, read-only SQLite.

Oracle exposes version, task and keyed cases only. Compare lineage, master, outcome, tables, derivatives and runtime per ID. Validate candidate-only dependencies, counts, findings, limits, bindings, provenance, masterHashAfter and sqliteSequence separately. Four empty sqlite_sequence tables are expected and 113 are absent. Preserve nullable journal values.

R02 event status is derivatives.r02.eventStore.status and explicit absence reason is in the same object. R03 claim classification is derivatives.r03.applicability.claim.applicability (modern20, historical8, next-import1, absent88). Fourteen claim values have resume_attempts. Report all case IDs and observed counts after the final master rehash. Report only public field and ID on failure.

## Public operation supplement v1.2

Require r01, r02Recipe, r02Receipt, r03Recipe and r03Receipt as the five acceptance links. The public binding namespace also permits endpoint, journal and seed. Verify every supplied binding and pointer. A journal binding to /envelopes/0 describes the shared envelope; two Next cases have no journal table. The per-case frozen inventories establish applicability. The case, manifest and report representations retain the v1.1 contract.
