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
Its25 affected checks are running against retained-compat-release-frozen-r2.json.
Preliminary output includes passing graceful EOF/signal recovery and two failing
promotion/post-output cases; final failure details and consolidated fixes remain
pending. The full retained suite has not been qualified by these results.

Static production review found no defects. Fixture corrections retain independent
mixed retry/continuation and prior-Step echo coverage, exact graceful/crash reasons,
direct managed shutdown recovery and intermediate-off claim consumption. These
tests still require affected live checks, a frozen release artifact, full retained
runtime/bridge/consumer checks and final evidence review before acceptance.
Unrelated M0E work and its independent suite remain separate and open.
