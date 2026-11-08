# M0E public evidence and cleanup — tester brief v1.10

Replaces provisional v1.10 and supersedes independent v1.9 corrections. Public
contract v1.2 and public fixture contract v1.7 remain authoritative. Stable IDs:
M0E01 provenance, M0E02 benchmark, M0E03 isolated execution, M0E04 corpus,
M0E05 comparison, M0E06 report/publication/cleanup, M0E07 qualification.

Plan first. Treat supplied roots/wrappers as opaque. No production reads,
introspection, SQL, builds, installation or external/provider calls.

Public CLI: bun --no-env-file rust/tools/run-session-corpus.ts --describe.
Run options: --target baseline|rust|compare --baseline-root ABS --bun ABS;
rust/compare add --rust-bin ABS --host ABS; optional --case ID --output ABS.
Benchmark options unchanged, including --samples 1 --warmups 0.

Preserve ten cases/34 clauses, native 20 executable/14 blocked, deadlines,
provenance, arbitrary JSON normalization, atomic publication and exit conventions.
Do not invent normalized keys. Resolve raw_operation_indexes through operation.index.
Indexes may include earlier subscenarios. Match case/target, Session, item, type,
request and chronological phase:

- C04.synthetic: same synthetic ID across distinct Sessions conflicts; original
  unchanged, destination empty.
- C05.synthetic-user: synthetic first, same-ID user in same Session conflicts;
  original unique/unchanged.
- C06.missing: cancellation of never-admitted D succeeds, leaving A/C unchanged.
  Earlier B cancellations are separate valid phases.
- C07.default/queue: one ordered inbox contains A/B. A omitted delivery becomes
  steer; B explicit queue remains queue. Neither requires a single-item inbox.

Operational fixture: full compare fails exit1, retaining authentic acknowledgements,
available other-target observations, unsupported reasons and later fresh attempts.
Missing C02.delivery Rust observation stays null; find unanswered attempted request
globally with response:null. Preserve OPERATION_ERROR/CASE_ABORTED rules.

Cleanup fixture: compare/C01 retains both passing clauses/case/counts while overall
fails CLEANUP_FAILED/exit1. All flags remain true when resources are gone despite
deliberate nonzero shutdown. Verify actual owned process identities including
ledger exit entries, not exit claims alone. Distinguish surviving identities from
reused PIDs; never kill historical PIDs. Reset only while fixture processes absent.

Inputs: existing artifact/root and operational/cleanup executable/manifest env
variables; schemas unchanged. Genuine public report is supplied separately by
coordinator: /home/btnt51/ai/opencode/rust/target/qualification/m0e-all-baseline-r2.json.
Check all34 clauses against it before live reruns; recorded evidence does not
replace live validation. Prior metadata/readiness clarifications remain in public
contract and v1.9 examples.

Ownership: test_m0e_corpus.py and dedicated fixtures/m0e only. Await freeze release.
From rust/: python3 -m unittest discover -s e2e -p test_m0e_corpus.py.
Coordinator runs retained M0B/canonical checks. Report actual results and sanitized
public failures.
