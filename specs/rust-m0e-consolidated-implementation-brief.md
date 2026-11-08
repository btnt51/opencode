# M0E consolidated corrections — implementation brief v1.10

Replaces provisional v1.10; supersedes independent v1.9 corrections. Public
contract v1.2 and fixture contract v1.7 remain authoritative. Stable IDs:
M0E01 provenance, M0E02 benchmark, M0E03 isolated execution, M0E04 corpus,
M0E05 comparison, M0E06 report/publication/cleanup, M0E07 qualification.

Preserve ten cases/34 clauses, native 20 executable/14 blocked, provenance/import
guards, schemas, error categories, atomic publication and 75-second operation/start
deadlines. No new flags, fields or fault modes.

M0E03/06: give the CLI provenance-probe subprocess TMPDIR/TMP/TEMP inside existing
disposable state. Enforce existing deadlines against owned process trees, including
descendants. Finish termination before recursive removal or truthful cleanup
reporting. Preserve reopen state and timeout/provenance rejection behavior. Use
bounded current ownership tracking; avoid speculative process-management scope.

M0E04–06 verification corrections:

- Absent observations remain null. Find attempted C02/Rust unanswered requests in
  global operations; do not fabricate observation indexes.
- Cumulative raw_operation_indexes may include earlier subscenarios. Match case,
  target, Session, item, type and chronological phase. Retained public evidence for
  C04.synthetic, C05.synthetic-user, C06.missing and C07.default/queue satisfies the
  contract; correct test selection without production outcome changes.
- Check actual owned process identities, including ledger exit entries. Filtering
  only unmatched starts makes liveness verification vacuous. Never kill potentially
  reused historical PIDs.
- Global cleanup failure preserves completed outcomes/counts. Flags reflect actual
  resource state independently of nonzero shutdown exit.

Production ownership: only rust/tools/run-session-corpus.ts. Tester owns dedicated
test_m0e_corpus.py and fixtures/m0e. No benchmark, generator, SDK, native, host,
application, dependency, schema or generated-client edits. Preserve four genuine
benchmark lanes, per-lane caches and warm-sample behavior.

Coordinator releases freeze first, protecting live M0B and frozen artifacts. First
validate all34 evidence checks against the saved genuine baseline report without
application launches; correct consolidated defects together. Then affected
operational/cleanup checks, full independent nine, retained M0B, canonical checks
and affected review. Standalone successful counts do not replace suite evidence;
qualification remains partial R3 admission coverage.
