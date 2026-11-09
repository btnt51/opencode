# M0G execution/restart baseline — status, 2026-11-09

**Accepted for the declared M0G reference profile.** See rust-m0g-closure.md.
Paired v1.0 briefs, negative-operation addenda v1.2 and evidence/timing
clarifications v1.3 remain normative. Whole M0/M2/M3 and original M0–M8
obligations remain open.

## Implemented reference profile

The reusable CLI executes actual pinned TypeScript V2
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a through public SDK interfaces,
persistent isolated SQLite, retained events, a passive observation plugin and
owned deterministic HTTP Responses provider. It records ordinary completion and
reopen, a real503 retry, and active SDK-owner SIGKILL/automatic recovery/terminal
reopen. Ten clauses preserve raw operations, request correlation, durable identity,
chronology, actual exit status, provenance and cleanup evidence.

Workspace provenance derives verified pinned manifests and canonical source paths;
ordinary third-party dependencies remain allowed. Supplied Bun startup is bounded
from CLI process start, including pre-version checks, by75s plus10s teardown.
Matching zombie identities do not silently qualify as successful reaping.
No native Rust behavior, baseline production source or application API changed.

## Evidence

Artifacts are retained under the main workspace rust/target/qualification.

| Gate | Actual result |
| --- | --- |
| Initial genuine corpus | m0g-first-corpus-r1:3cases/10clausesPASS,exit0,190.196s; historical pre-review source |
| Classifier-fixed positive G01 | m0g-fixed-g01-r3:3clausesPASS,exit0,73.826s |
| Classifier-fixed full corpus | m0g-fixed-full-r3:3cases/10clausesPASS,exit0,167.334s;errors[],cleanuptrue,stable source; before final startup-budget correction |
| True workspace substitution | m0g-workspace-substitution-r3:exit1,10.746s,BASELINE_IMPORT_ESCAPE at copied SDK core dependency; genuine third-party watcher allowed separately |
| Final strict/build/canonical checks | m0g-final-static-r3:all exit0,stable sources; root bun run check35/35 |
| Final startup-timeout probe | m0g-n1-direct-r3:expected exit1,75.172s,no outer watchdog,stable sources; sanitized version-stage deadline diagnostic |
| Independent process proof | m0g-n1-direct-r3-process-proof.json:all3 ledger identities absent;no coordinator signals |
| Affected static review | CLEAR after final request/response evidence assertion correction; no outstanding scoped defects |
| Final independent11-test suite | m0g-independent-final-r4:11/11PASS716.928s,exit0;stable sources |
| Final genuine corpus | m0g-final-corpus-r4:3cases/10clausesPASS180.652s,exit0;errors[],cleanuptrue,file==stdout,stable sources |
| Final cleanup/evidence review | 13identities absent without coordinator signals;N3modes restored+ownedtree removed;final review accepted profile |

Final test SHA256:
c70143926f028de09df85261c158765bbc12cf4bb227de759ee47d90d006c833.
Fixture SHA256:
856c00f3e09361dde7bef5faa3ade0295d24d3a0a498b8ffdbedf51fe0e757c1.
The final suite uses fresh runtime fixture manifest m0g-faults-r7/manifest.json.
N3 cleanup permission restoration is a separate root action after termination;
it must not rewrite the application's cleanup-failure report.

## Retained failures and review corrections

Initial independent7/7 execution was insufficient acceptance evidence: positive
checks accepted failed reports. Strengthened tests require actual all-pass results,
empty errors, complete cleanup, request/retry/restart facts and full reopen history.

An overbroad provenance correction misclassified genuine @parcel/watcher and
failed bootstrap. Sanitized stage/rejection diagnostics identified the cause;
verified workspace-name/canonical-path classification corrected it. A disposable
SDK-core dependency copy now exercises the intended rejection, with other installed
dependencies prepared separately. The original baseline remains clean.

Negative-focused-r2 failed to complete by85s; failfast left N2/N3 unrun. Analyst
recheck retained the85s application bound and95s emergency watchdog, separated
SIGKILL chronology from later owner-reaped proof, and required unchanged reaping
gates. The startup budget now includes pre-version work. Root externally cleaned
that failed invocation's matching identities; this was not application cleanup.

One subsequent independent suite was deliberately aborted for a confirmed G03
request/response assertion defect, rather than continued as acceptance evidence.
Its owned process identities were verified absent; recorded N3 modes were restored
and the leftover owned tree removed. Operator-abort/restoration artifacts remain.
Final assertions now inspect the request link and response flags separately.

All declared M0G acceptance gates are now satisfied and hash-bound by
m0g-qualification-final-r4.json; final evidence review found no unresolved findings.
Full M0 remains open. Runtime validation used local fixtures and synthetic
credentials without external model calls or user profiles.
