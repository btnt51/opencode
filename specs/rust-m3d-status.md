# M3D shared logical-Step recovery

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

## Historical4ff qualification — unaccepted

That historical candidate remained unaccepted. Its implementation used the persistent
worktree `rust/target/continuation-worktree`, branch `rust-continuation`, source
checkpoint `ab54e85ec4`, plus the scoped waiter-fixture correction below. The retained production guard is committed in `c6b34291ab`;
This section describes historical qualification; current evidence is above. Historical `/tmp` paths below describe
older runs and are not current workspaces or surviving evidence.

The frozen optimized artifact is `rust/target/compat/release/opencode-rust`,
SHA256 `4ff4939c103ba4ad00dd27369a780a4aa3ea0a0601b146cece1d1cdf6ce0b2fb`.
Keep the original accepted M3C release and frozen M3D fixture release `a24c9766`
separate; neither has been replaced by this qualification candidate.

Current evidence lives in `rust/target/qualification`:

| Gate | Evidence | Actual result |
| --- | --- | --- |
| Rust formatting, locked/offline all-target Clippy, workspace tests | `retained-compat-production-frozen-r1.json`, `retained-compat-clippy-r1.log`, `retained-compat-rust-tests-r1.log` | Passed;36 tests include16 coordinator and20 shared-driver cases |
| Optimized locked/offline build | `retained-compat-release-build-r1.log` | Passed in17m44s; exact4ff4939c artifact above |
| Canonical Bun lint/typecheck | `consolidated-bun-check-r5.log` and `.exit.json` |35/35 tasks passed in4.218s;0 lint warnings/errors |
| Affected bridge-host typecheck | `bridge-host-typecheck-open-r1.log` | Passed |
| Complete bridge/bootstrap runtime | `retained-compat-bridge-release-r1.log` and `.exit.json` |129/129 passed in1044.060s;exit0;binary hash unchanged |
| TUI/Node consumer proofs | `retained-compat-consumer-r1.log` and `.exit.json` |8/8 passed in29.98s;exit0 |
| Additional cancellation matrix | `m3d-cancel-qualification-runtime-r3.log` and `.exit.json` |9/9 passed in95.918s;exit0;frozen4ff binary unchanged |
| Full retained/native recovery runtime | `retained-compat-full-v14-release-r2.log` |FAILED at151 tests:150 passed,1 waiter-witness failure;2462.444s;exit1 |
| Previously unexecuted M3B/C/D cases | `retained-compat-unrun57-release-r1.log` and `.exit.json` |57/57 passed in1072.451s;exit0 |
| Corrected M3A waiter fixture | `retained-http-waiters-fixed-r1.log` and `.exit.json` |1/1 passed in20.277s;affected static review CLEAR |
| Previous full retained qualification | `retained-compat-full-waiters-release-r3.log` |Stopped after160 tests:159PASS/1ERROR near-body-limit drain.started;not qualified |
| Near-limit diagnostic qualification | `retained-near-limit-diagnostics-r4.log` / `near-limit-r4/` |1PASS23.998s;reviewCLEAR;exact900k IDs;truthfulsigkill/-9 vs public-close/0 manifests |
| Previous near full qualification | `retained-compat-full-near-release-r4.log` |Stopped after5 tests:4PASS/1ERROR;JSONL Agent.kill accidental diagnostics attribute;4ff unchanged;not qualified |
| Restored JSONL helper | `retained-near-jsonl-affected-r5.log` |2PASS30.363s;full-class reviewCLEAR;a39M3A;4ff unchanged |
| Previous full retained qualification | `retained-compat-full-near-release-r5.log` and `.exit.json` |FAILED after205 tests:204PASS/1FAIL in4900.327s;17 not executed;M3C after-replacement BUSY witness missing;4ff unchanged |
| Unchanged isolated M3C quota reproduction | `retained-m3c-wait-quota-repro-r1.log` and `.exit.json` |1PASS8.064s;4ff unchanged;full-run failure remains unclassified |
| Latest full retained qualification | `retained-compat-full-qwait-release-r6.log` and `.exit.json` |FAILED after197 tests:196PASS/1FAIL in4237.492s;25notrun;Retry-After date delay6977 below unsupported fixed7000 bound;4ff stable |
| Unchanged isolated DateHint reproduction | `retained-m3b-date-hint-repro-r1.log` |1PASS8.314s;original6977 lacks evaluation timestamps;no product verdict |
| Source/coverage review of M3D01–08 | Final diff from accepted M3C `a54721f885` | No confirmed production defect; cancellation coverage qualified; final evidence review awaits full run |

The earlier full runtime started with the corrected actual-SIGKILL/independent-HTTP-and-JSONL
attempt11 case; it passed with durable LIMIT_EXCEEDED, steps1/physicalAttempts11,
matching terminal/settlement period, awaitIdle null and no request12. Inputs are
bound by `retained-compat-full-v14-frozen-r2.json`; invocation is recorded in
`retained-compat-full-v14-failfast-r2.json`. Earlier failed/interrupted runs remain
unqualified and preserved. See [retained compatibility status](rust-retained-compat-status.md)
for public-contract corrections and the complete correction history.

Final static review confirms actual native use of shared `run_step`, durable
settlement/decisions, separate allowances, cancellation/commit precedence and
instance routing. It identifies a P2 acceptance gap in M3D04/06/07 public tests:
malformed cancellation controls, completed/nonretry targets, repeated cancellation
during cleanup, acknowledgement order and unrelated-call preservation. These
requirements remain mandatory. The first full retained run on the corrected fixtures stopped at151 tests because
its HTTP waiter witness did not observe eight registrations before the5000ms
provider deadline. The unchanged isolated case then passed in15.721s. Analyst
review found no production defect and settled WAIT01–04: preserve defaults,
use60000ms only for this case's seed/recovery attempts, explicit provider gates,
75-second client/event bounds, matching running history before admission and at
the409/BUSY witness, exact interruption/reply/inbox/accounting assertions and
bounded cleanup. The corrected case passed in20.277s; affected review is CLEAR.
The failed full run remains unqualified. All57 unexecuted M3B/C/D cases passed
separately. The fresh complete222-test run stopped after160 tests:159 passed,
and the near-body-limit HTTP drain-ID case timed out waiting for drain.started.
The unchanged isolated repetition passed in16.047s on the same4ff binary; root
cause investigation remains open. A complete passing run is still required.
The failed run's frozen inputs are
`retained-compat-full-waiters-frozen-r3.json` and selectors
`retained-compat-full-waiters-selectors-r3.json`.

The separate cancellation module now closes the identified matrix gap without
changing the running222-test inputs. Its first run failed7 setup cases and2
fixture cases; the second passed8/9 with one incorrect concurrent-RPC expectation.
The test owner corrected fixture dependency links, callback/disposal cleanup,
validation/FIFO/busy expectations and process/pipe teardown. Analyst briefs v1.1
retain CANCEL01–07 unchanged. Final affected static review is CLEAR; all9 cases
passed in95.918s on4ff4939c, with hashes bound by
`m3d-cancel-qualification-frozen-r3.json`. Both failed runs remain preserved and
unqualified. Canonical Bun lint/typecheck was repeated after the new fixtures and
passed35/35 in4.218s. No application code was changed for this qualification.
Successful real tool output literally
`TOOL_FAILED` is a documented nonblocking regression-test gap: production tracks
actual execution independently of result content.

M0E is accepted separately as a partial R3 admission corpus; it closes neither
full M0 nor M2/M3. Instructions, actual compaction, controls, jobs, broad plugin
compatibility and the remaining migration stages retain their original scope.

## Historical implementation and qualification record

2026-11-08: implementation candidate passes component and focused cancellation
checks. Full native/retained qualification and final review remain pending.
This does not complete M3D or the Rust migration.

Contracts: [implementation brief v1.5](rust-m3d-implementation-brief.md),
[public tester brief v1.5](rust-m3d-tester-brief.md),
[public schedule v1.3](rust-m3d-public-contract.md),
[fixture authoring](rust-m3d-public-fixtures.md) and
[public testcase corrections](rust-m3d-public-test-corrections.md).

## Candidate and boundaries

Worktree /tmp/opencode-rust-continuation, branch rust-continuation. Initial
source checkpoint e2d3b1e49b was explicitly unvalidated. Subsequent corrections
preserve terminal attempt deadlines, settle incomplete echo arguments with linked
TOOL_FAILED results, and cancel retry requests without disposing SDK instances.
Native logical execution uses shared run_step; physical/legacy behavior remains
a required regression gate.

Experimental M3C was independently accepted in a54721f885 after all364 Python
regressions,16 Rust callback tests and8 TUI/Node proofs plus Rust/Bun checks.
Both original frozen jobs are terminal and their build/runtime restriction is
lifted. Original qualified release remains untouched at SHA256
92f847ab5ec23bb2488d2e2e60bf4f7cec791f590e0da26fb0c939ec6b913701.

## Actual M3D checks

- Production-only locked/offline Cargo check passed after D1/D2/D3 corrections.
- Workspace cargo fmt --all -- --check passed after owner-scoped formatting.
- Public Rust driver suite:20 passed,0 failed,0 ignored,0.02s execution
  (52.60s compilation), exit0; /tmp/m3d-public-driver-r3.log. Subsequent test
  changes were formatting only. Earlier invalid overflow fixture used delay0;
  that run passed18 cases then hung and was intentionally terminated. Corrected
  input uses delay2 at u64::MAX-1, with bounded waits and separate zero-delay case.
- Host typecheck passed, including owner's post-cancellation check. Initial
  focused checks exposed missing filtered-install module/type links; corrected
  environment resolves SDK/plugin imports to their own worktree packages.
- Isolated release build passed in1m46s; /tmp/m3d-release-r1.log. Release SHA256:
  e2bc0dbe5393811754e73656d65fbeec3b814a035c4c77b144af003a7fb634b3.
- Direct host and native Effect cancellation:2 passed in19.785s, exit0;
  /tmp/m3d-retry-cancellation-native-r2.log. First attempt failed during plugin
  opening because copied temporary fixtures lacked public package resolution;
  tester added per-fixture dependency links and explicit setup assertions.

Fresh public test owners received only public contracts/observations, never
production reports/diffs. All four legacy SQLite artifacts were copied opaquely;
no SQLite inspection or editing.

The first full native run completed:29 tests in331.120s,26 passed,1 failure and
2 errors, exit1 (/tmp/m3d-native-full-r1.log). A four-case follow-up completed
in42.981s:1 passed,3 failed (/tmp/m3d-runtime-contract-affected-r2.log).
Physical recovery passed after using its public physical-profile result fields.
Remaining failures include a stale retry-event expectation, a terminal-event
assertion using an unmatched backlog, and a confirmed production defect:
synthetic TOOL_FAILED results incorrectly emit tool.completed despite no tool
execution. Analyst runtime briefs v1.1 specify separate owner-scoped fixes.
The corrected release (SHA256
 ef8ccb51a768a2713023403ddda8b9e619b34038d49d19e72224d35baf12154d)
built successfully in1m40s. Five affected public scenarios passed in54.656s,
exit0 (/tmp/m3d-runtime-affected-r3.log), including valid tool completion and
physical recovery. Focused review found no production defect. Its requested explicit
settled-period outcome assertions were added in two tests and re-reviewed: P2
resolved. An executed tool returning the literal TOOL_FAILED remains an explicit
coverage risk; the valid-completion regression uses JS:hello. All-target Clippy exit101 found
six needless-lifetime warnings in the shared driver trait; corrections pending.
The corrected full native corpus passed:30 tests in360.538s, exit0
(/tmp/m3d-native-full-r2.log), on the same ef8ccb release and test SHA256
b7c51380fd962c88c4c88ff578dbc71de55d244ec6cb86d0c160aafa467fb01e.
No runtime inputs changed during this run. Driver-trait Clippy correction is now
completed and re-reviewed without defects. All-target Clippy with -D warnings
passed in15.20s; workspace tests passed36 (16 coordinator +20 driver), compilation
47.73s; workspace formatting passed. Final release built in1m27s, SHA256
a24c976628813520b16b1392c7352460f04f59fd757b953d39e6c7d1259d8fda.
A combined frozen runtime regression (M2A/B/E/F/G/H + M3A/B/C/D) is running;
no result claimed yet. These passes do not qualify M3D; retained suites, remaining
checks and final full review remain required.

## Remaining gates

Run retained suites, all-target
Clippy with warnings denied, workspace tests, affected SDK/tool typechecks,
canonical full Bun check and final independent review. Fix failures through their
owners; no assertion weakening. Benchmark provenance still requires a genuine
pinned baseline separate from edited target SDK sources; do not waive its guard.

Instructions, actual compaction strategies, Responses/WebSocket transports,
controls, jobs, broad plugin-domain parity, full M0/M2/M3, data migration and
release readiness remain open. All current provider tests are synthetic loopback;
no paid/external provider calls or user profiles.

## Qualification recovery — 2026-11-09

The temporary worktrees/logs and prior running processes disappeared after an
environment reset. Commits and on-disk release artifacts survived; no terminal
result is claimed for interrupted runs. Workspaces and evidence now live under
rust/target on persistent storage. Continuation HEAD013602986c remains separate
from the accepted foundation branch.

Canonical full Bun check on the identical013602986c check-worktree passed35/35
(34cached),47.494s,exit0. Durable log:
rust/target/qualification/m3d-bun-check-r2.log.
Initial recovered runtime run was deliberately stopped(exit130) after startup
failures: the prescribed bootstrap's five dependency links were missing, causing
Bun to fail resolving zod for the legacy adapter. No application fix was needed.
After bootstrap, one public startup/persistence scenario passed in11.030s.
New runtime and bridge regression jobs are running on frozen releasea24c9766;
results remain pending in rust/target/qualification/execution-state.json.

Uncommitted M0E harness files in the old temporary checkout were lost. Paired
recovery briefsv1.4 retain all10cases/34clauses and strict pinned provenance;
reimplementation takes place only in the persistent continuation worktree.

### Latest waiter-quota investigation

The r5 full run is terminal, exit1; it is not a passing qualification. Its M3C
wait-slot case missed the BUSY witness after replacement. An unchanged isolated
repetition passed in8.064s. Neither result establishes the cause. QWAIT01–05
require case-local60000ms held execution, public root/waiter state at each quota
witness, exact correlation and cleanup; shared defaults and quota assertions
remain unchanged. Focused validation, affected review and a fresh complete
qualification remain required. Native Instructions are a separate uncommitted
candidate and were not used by the frozen4ff retained run.

QWAIT focused qualification: corrected test SHA256
`5fcaad2996db1ac82c4cef0a0f53cbff18df747bb46284e842dafcdc57bc0a06`
passed1/1 in16.145s on frozen4ff (`retained-qwait-focused-r3.log`/exit marker).
Affected static review is CLEAR. Ten public snapshots in
`qwait-focused-r3/qwait-public-witnesses.jsonl` preserve exact quota witnesses,
held roots, independent completion and labeled requests. Earlier r1/r2 diagnostic
fixture runs failed before valid quota testing and remain preserved. The original
full-run failure remains unclassified; fresh complete qualification is required.

### HTTP-date fixture correction

The r6 full run is terminal, exit1, not qualified. QWAIT and the near-limit case
passed; the new failure is the M3B HTTP-date oracle. An absolute target generated
before dispatch and truncated to seconds need not retain7000ms at classification.
DATE01–04 require exact header/UTC target, truthful provider/reader/consumer clock
brackets, derived jitter/cap-aware delay bounds, date dominance, date-arm request
deltas, cancellation and cleanup. Numeric arms and production4ff remain unchanged.
Focused timing runs and affected read-only review precede any fresh full run.
Earlier6977ms cannot be classified precisely without its missing timestamps.

DATE01–04 focused correction is qualified: final M3B source SHA256
`5314bdc9e7355435cf8529aa851bed28d7c0d95641a6a5cd3457dd4639e56f48`;
`retained-m3b-date-hint-focused-r6.log` passed1/1 in10.697s on unchanged4ff.
Truthful timing/unit/clock-profile artifacts are retained in
`date-hint-focused-r6/m3b-date-hint-result.json`; final affected review CLEAR.
Numeric arms, date request delta1, interruption and cleanup checks remain.
The corrected oracle derives bounds from absolute target and observed timestamps;
it does not retroactively qualify the failed197-test run. Fresh full qualification
of the current candidate remains required.
