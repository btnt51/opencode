# Retained recovery compatibility — status

2026-11-09: full retained/M3D qualification remains open. The historical frozen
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
AST checks passed; static review and four focused runtime checks are in progress
(retained-compat-v14-focused-r1.log). The full bridge/bootstrap129 check is running
on the same frozen release (retained-compat-bridge-release-r1.log).
The full retained suite has not been qualified by these results.

Static production review found no defects. Fixture corrections retain independent
mixed retry/continuation and prior-Step echo coverage, exact graceful/crash reasons,
direct managed shutdown recovery and intermediate-off claim consumption. These
tests still require affected live checks, a frozen release artifact, full retained
runtime/bridge/consumer checks and final evidence review before acceptance.
M0E is accepted separately as a partial R3 admission corpus; this does not close
full M0, M2 or M3.
