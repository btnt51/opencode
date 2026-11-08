# M0E immutable admission baseline — status

2026-11-09: full M0E remains unaccepted. The initial recovered C01 baseline
scenario passed2/2 clauses through the real pinned V2 HTTP application. Raw
admission replies preserved the original message ID and first payload on retry;
the final inbox contained exactly one original entry. Cleanup flags were true;
atomic output and stdout bytes matched. Provenance listed649 actual workspace
modules. Report: rust/target/qualification/m0e-c01-baseline.json.

The minimum actual Bun-parent delayed-close gate also passed: real SDK/HTTP
readiness, delayed request parsing, scope shutdown, acknowledgement and exit0.
Earlier pipe EPERM errors reproduced without SDK in the default tool sandbox;
the identical probe and genuine gate succeeded with the runtime sandbox override.
No application keepalive, timeout increase or provenance waiver was introduced.

The previous temporary checkout was lost. Recovery now uses persistent worktrees:
rust/target/continuation-worktree and rust/target/v2-baseline, pinned at
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Partial source/test checkpoint09f3a850b9
is explicitly incomplete and unvalidated. Paired recoveryv1.4/recheckv1.5 briefs
preserve the normative public contractv1.1.

Remaining: all10baselinecases/34clauses, honest20-executable/14-blocked Rust
comparison, dirty/extra/escaped provenance rejections, full report/error/
atomicity/cleanup verification, allfour benchmarklanes, retained M0B checks,
focused typechecks, canonical check and independent review. Test semantics must
come from raw public operations; normalized remains arbitraryJSON. Boundary,
deadline and cleanup corrections have been applied to the candidate after C01;
focused tool typecheck and diff checks passed. Full runtime validation is pending.

No registry rows or full M0/M2 milestone are qualified by this one case. Wider
API/CLI/plugins/media/execution/Instructions/compaction/controls/jobs/platform/
performance obligations remain open. Runtime tests use only isolated local state
and synthetic loopback providers, with no external model calls.
