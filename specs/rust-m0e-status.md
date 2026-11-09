# M0E immutable admission baseline — status

2026-11-09: M0E01–07 is accepted for partial R3 admission qualification after the
independent nine-test suite passed in1168.225s and final evidence review cleared.
See [acceptance and exact artifact boundaries](rust-m0e-closure.md). Full M0/M2
and broader parity/performance remain open.

Historical recovery: the initial recovered C01 baseline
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

Subsequent real baseline execution passed all ten cases/34 clauses. C10 explicitly
enables public events.persist before admission and on reopen; the default profile
does not retain event payloads. This is recorded in public contract v1.2 and paired
profile brief v1.8. Native comparison after missing-cancel correction passed all
20 supported clauses, with 14 predeclared blocked and expected exit3. Dirty,
extra and escaped source variants rejected with preserved existing outputs.
Reports: m0e-all-baseline-r2.json and m0e-all-compare-fixed-cancel-r2.json under
rust/target/qualification.

Independent suite r2 remains failed: nine tests, four passed/five failed,
1177.012s. Subsequent affected run r4 passed the cleanup fixture but rejected
valid C04 synthetic evidence (two tests, 286.160s, one failure). Analyst audited
all34 clause parsers against the genuine report: five evidence-selection defects
use earlier entities/phases or expect one item instead of the specified A/B inbox.
Consolidated paired v1.10 briefs preserve the public contract and assign these
corrections together; no application change follows from those five cases.

Benchmark failure was isolated to shared Bun cache after the baseline SDK lane.
Removing only the owned cache/bun resolved the controlled reproduction. Per-lane
cache isolation preserves warmup/sample reuse; the actual four-lane benchmark now
passes (m0e-benchmark-fixed-cache-r1.json). No speedup claim follows from this run.
Owned TMP containment and CLI process-group cleanup passed a genuine C01 run:
2/2 clauses, atomic stdout/file equality, cleanup flags true and recorded state
directories actually removed (m0e-cli-cleanup-c01-r1.json). Negative cleanup and
full independent acceptance still require the consolidated verification.

The affected negative run r5 passed cleanup but rejected missing exit ledger rows
after intentional SIGKILL. An OS audit confirmed all28 recorded identities absent.
Paired v1.11 clarifies that actual termination, rather than impossible post-kill
logging, is authoritative. Every identity remains checked, including recorded
exits; cleanup-fixture normal-exit/nonzero-code checks remain strict. Corrected
retained ledger checks passed, focused review was clear, and the actual operational
rerun passed1/1 in319.536s (m0e-operational-affected-r6.log).

Full independent r3 then completed:9 tests in1357.852s, eight passed; only the
benchmark test's one-physical-newline expectation failed. The actual legacy
benchmark pretty JSON contained four passing lanes. Paired v1.12 preserves that
format and corrects only the stdout assertion. Focused benchmark passed1/1 in
31.939s (m0e-benchmark-focused-r4.log); corrected full nine-test r4 is running.

Retained M0B passed all seven tests in577.356s, including genuine benchmark
execution, registry schema, drift/error handling and deterministic generation
(m0e-retained-m0b-r1.log). Focused changed-tool typechecks passed.

The final full nine-test rerun passed; no M0E review findings remain. A separate
complete comparison on recovery release4ff4939c passed20 supported clauses with
zero failures and14 predeclared blocked, expected exit3. Cleanup flags are true,
errors empty and stdout equals the file. The larger migration obligations below
remain open.
Canonical root check passed 35/35 tasks, but does not itself qualify these runtime
tools. Test semantics must come from raw public operations; normalized remains
arbitrary JSON.

No registry rows or full M0/M2 milestone are qualified by this one case. Wider
API/CLI/plugins/media/execution/Instructions/compaction/controls/jobs/platform/
performance obligations remain open. Runtime tests use only isolated local state
and synthetic loopback providers, with no external model calls.
