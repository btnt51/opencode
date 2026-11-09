# Retained recovery compatibility — status

## Current qualification — 2026-11-09

Declared experimental M3D01–08 and retained compatibility are accepted on the
current optimized candidate:
`rust/target/native-instructions/candidates/native-instructions-v14-release-r1/opencode-rust`,
SHA256 c9766f05bbf4eeee704d9d589af70e44e4662f6a97b06875de99b40a517e99a6.
See [acceptance](rust-m3d-closure.md). Historical4ff failed full runs remain
unaccepted; this disposition does not retroactively qualify them.

Current evidence under rust/target/qualification:

| Gate | Actual result |
| --- | --- |
| Frozen retained runtime | ni-release-retained-full-r7:222/222PASS5179.615s,exit0 |
| Bridge/bootstrap | ni-release-bridge-r1:129/129PASS985.562s,exit0 |
| Additional cancellation | ni-release-cancel-r1:9/9PASS79.396s,exit0 |
| Retained TUI/Node | ni-release-consumers-r2:8/8PASS28.63s,Node24.21.0,contract60000ms |
| Fresh Rust gates | ni-release-rust-gates-r1:fmt0,strictlockedofflineClippy0,36testsPASS |
| Canonical Bun |35/35PASS; current package/bridge-host source unchanged fromc6b34291ab |
| Final review/source binding |CLEAR;14production+10retainedtest hashes matchrelease/current |

Hash-bound index: m3d-current-qualification-r7.json. Retained TUI/Node tests do
not establish native V2 HTTP consumer parity. Literal-success TOOL_FAILED is a
nonblocking standalone coverage limitation; classification independently follows
actual execution, as verified statically and by required malformed/valid-call tests.
Full M0/M2/M3, NI07, broad plugin/provider/API parity, user-data migration and
release readiness remain open. No new M3 functionality was added for this audit.

## Historical qualification records

At the historical checkpoint, full retained/M3D qualification was open. The historical frozen
runtime run had219 tests, seven failures and one error. Paired COMPAT01–07 briefs
and the v1.3 cross-accounting addendum preserve the full public obligations.

COMPAT01 production correction preserves restored InFlight state and rejects
exhausted abandoned ordinary work before preparing/admitting another request.
Ten ordinary decisions are counted separately from immediate rebuild allowances;
root128 and completed provider-failure outcomes remain unchanged. No new schema
or protocol field is introduced.

Evidence under rust/target/qualification:

- retained-compat-build-r1.log: isolated debug build passed in6m16s.
- Formatting passed; retained-compat-clippy-r1.log passed locked/offline all-target
  Clippy with warnings denied in2m37s.
- retained-compat-rust-tests-r1.log:36 workspace tests passed.
- consolidated-bun-check-r4.log:35/35 canonical tasks passed in4.313s.
- retained-compat-abandoned-debug-r1.log: actual ten ordinary retry decisions and
  abandoned request11, managed recovery LIMIT_EXCEEDED with steps1/physicalAttempts11
  and no request12;1 test passed in129.271s. The synthetic provider prints an expected
  connection reset during forced shutdown; this is not a failed test.

Debug artifact: rust/target/compat/debug/opencode-rust,
SHA256 cd14c487a8186f0bf2f6448049498ce8e096b7070e855cb81cc4e842c1d90ef1.
Production snapshot: retained-compat-production-frozen-r1.json.

The isolated optimized release build completed in17m44s, artifact
rust/target/compat/release/opencode-rust, SHA256
4ff4939c103ba4ad00dd27369a780a4aa3ea0a0601b146cece1d1cdf6ce0b2fb.
The affected release run completed:25 tests in749.972s,22 passed and3 failed.
The failures were fixture defects: an unsupported300000ms CLI deadline, an
unconsumed successful request record crossing test phases, and subscribing to
live-only HTTP SSE after a startup failure had already occurred.

A separate public probe on this release killed the agent with stdin open after
admitted request11, then reopened independent opaque database copies through HTTP
and JSONL. Both exposed durable LIMIT_EXCEEDED with steps1/physicalAttempts11 and
awaitIdle null. JSONL captured from process creation also exposed execution.failed
and same-period execution.period.settled. Provider request count remained11.
Evidence: retained-compat-abandoned-public-probe-r2.json and its summary.

Paired briefs v1.4 settle the corrections. The tester completed scoped release-only
promotion gates and60000ms timeout, exact per-phase request consumption, durable HTTP
startup polling, and an independent SIGKILL/HTTP/JSONL attempt11 case. Syntax and
AST checks passed. Four focused checks completed in255.895s: the three corrected
retained cases passed; the new attempt11 case stopped on a test helper AttributeError.
The test owner corrected HTTP command calls/envelope assertions and removed a
strictly weaker duplicate case; affected static re-review was CLEAR. The first full
run then exposed a second test assertion defect: settlement failures use `code`,
with null `reason`, while durable history uses `lastExecution.reason`. The analyst
rechecked the unchanged v1.4 public contract; the test owner corrected this assertion
and affected re-review is CLEAR. The known-failing full run was intentionally
interrupted and is not qualified.

The complete222-test retained suite is running again with failfast enabled and the
corrected attempt11 case first (retained-compat-full-v14-release-r2.log). Exact source
hashes and invocation are retained in retained-compat-full-v14-frozen-r2.json and
retained-compat-full-v14-failfast-r2.json. No production code changed during these
fixture corrections. The corrected first case has now passed: actual SIGKILL,
independent HTTP/JSONL reopen, durable1/11 failure, same-period terminal settlement,
idle/null and no request12. The remaining full-suite cases are still running;
this first-case result does not qualify the full suite.
The eight TUI/Node consumer checks passed in29.98s
(retained-compat-consumer-r1.log). The complete bridge/bootstrap129 check passed in1044.060s on the same frozen
release (retained-compat-bridge-release-r1.log and .exit.json); exit0 and binary
hashes before/after match.
The full retained suite has not been qualified by these results.

Static production review found no defects. Fixture corrections retain independent
mixed retry/continuation and prior-Step echo coverage, exact graceful/crash reasons,
direct managed shutdown recovery and intermediate-off claim consumption. The additional cancellation matrix passed9/9 in95.918s after test-only fixture
corrections (m3d-cancel-qualification-runtime-r3.log); affected static review is
CLEAR. Canonical Bun check repeated after these fixtures passed35/35 in4.218s
(consolidated-bun-check-r5.log). Full222 retained runtime and final evidence review
still remain before acceptance.
M0E is accepted separately as a partial R3 admission corpus; this does not close
full M0, M2 or M3.

## Final retained run correction

The full222 selection stopped after151 tests in2462.444s:150 passed and one M3A
HTTP eight-waiter witness failed. The unchanged isolated case passed in15.721s;
no product defect was established. WAIT01–04 retain the quota, correlation and
interrupt semantics while isolating provider/client deadlines and explicit gates.
The scoped corrected case passed in20.277s with affected review CLEAR. Separate
execution of all57 previously unexecuted M3B/C/D cases passed in1072.451s. These
results do not turn the failed full run into a pass. The fresh complete selection
stopped after160 tests in2721.139s:159 passed and the near-body-limit HTTP drain-ID
case timed out waiting for its first drain.started event. Its unchanged isolated
repetition passed in16.047s on the same4ff release. The cause remains under
investigation; neither full run qualifies. Evidence: retained-compat-full-waiters-
release-r3.log and retained-near-limit-release-r1.log with terminal exit markers.

## Near-limit diagnostic qualification

The unchanged isolated near-limit case passed in16.047s; this did not explain the
full r3 failure. NEAR01–05 preserve900000-character IDs/defaults/all recovery
assertions while surfacing reader EOF/errors, ordered raw SSE/frame counts,
correlated HTTP replies and bounded diagnostic manifests. Final affected static
review is CLEAR. Focused r4 passed in23.998s on unchanged4ff; actual manifests
preserve seed sigkill/-9 and recovered public-close/0 across repeated cleanup.
Raw files contain exact900000-character started/stopped IDs; neither manifest
is truncated. Prior diagnostic artifacts remain retained, including the earlier
incorrect termination label. Evidence: retained-near-limit-diagnostics-r4.log,
its exit marker and near-limit-r4/*.json/*.sse.

A fresh full222-test failfast selection is running with this case first:
retained-compat-full-near-release-r4.log, frozen inputs
retained-compat-full-near-frozen-r4.json and selectors
retained-compat-full-near-selectors-r4.json. Full qualification remains open.

Full near-diagnostic r4 stopped after5 tests in209.297s:4PASS/1ERROR.
The promotion-budget JSONL fixture reached Agent.kill(), where an accidental
HTTP-only diagnostics call references a missing attribute. This is a test-helper
regression introduced by NEAR, not evidence of a Rust product defect. Analyst
recheck/owner correction and a new complete run remain required. Binary4ff
hashes match before/after. The earlier full r3 failure remains unexplained.

The test owner removed the misplaced diagnostics lines; read-only review confirms
the complete JSONL Agent class matches pre-NEAR2576dbf74e and diagnostics remain
Serve-owned. The affected promotion-budget JSONL and near-limit HTTP cases both
passed in30.363s, exit0 (retained-near-jsonl-affected-r5.log);4ff unchanged.
Current M3A SHAa39fc4cd8793c63ddca087ff64506510c13fa1cb6413d07635afe3371226f078.
The complete222-test selection in retained-compat-full-near-release-r5.log is
terminal, exit1:205 ran in4900.327s,204PASS/1FAIL;17 were not executed. The M3C
wait-slot test missed BUSY after replacement. Binary4ff hashes match before/after.
The unchanged isolated case passed1/1 in8.064s (retained-m3c-wait-quota-repro-r1.log).
Cause remains unclassified. QWAIT01–05 require controlled held roots and public
waiter diagnostics without weakening quota witnesses or changing shared defaults.
Focused validation/review and a fresh complete passing run remain mandatory.

QWAIT focused qualification: corrected test SHA256
`5fcaad2996db1ac82c4cef0a0f53cbff18df747bb46284e842dafcdc57bc0a06`
passed1/1 in16.145s on frozen4ff (`retained-qwait-focused-r3.log`/exit marker).
Affected static review is CLEAR. Ten public snapshots in
`qwait-focused-r3/qwait-public-witnesses.jsonl` preserve exact quota witnesses,
held roots, independent completion and labeled requests. Earlier r1/r2 diagnostic
fixture runs failed before valid quota testing and remain preserved. The original
full-run failure remains unclassified; fresh complete qualification is required.

The r6 full222-test run has ended:197 executed in4237.492s,196PASS/1FAIL,25notrun,
exit1. Failure: test_retry_after_numeric_precedence_and_date_hints observed6977ms
against fixed>=7000. Frozen4ff unchanged; unchanged isolated casePASS8.314s.
The fixed date bound is not implied by absolute HTTP-date semantics. Paired
DATE01–04 briefs preserve numeric/cancellation checks and require measured bounds,
truthful timing artifacts and valid fixture preconditions. Original failure remains
unqualified/unclassified; no production defect or concurrency cause is inferred.

DATE01–04 focused correction is qualified: final M3B source SHA256
`5314bdc9e7355435cf8529aa851bed28d7c0d95641a6a5cd3457dd4639e56f48`;
`retained-m3b-date-hint-focused-r6.log` passed1/1 in10.697s on unchanged4ff.
Truthful timing/unit/clock-profile artifacts are retained in
`date-hint-focused-r6/m3b-date-hint-result.json`; final affected review CLEAR.
Numeric arms, date request delta1, interruption and cleanup checks remain.
The corrected oracle derives bounds from absolute target and observed timestamps;
it does not retroactively qualify the failed197-test run. Fresh full qualification
of the current candidate remains required.
