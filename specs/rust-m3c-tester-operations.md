# M3C public tester continuation operations

Product requirements remain M3C01–07 in the public tester brief and normative
public contract v1.2. This is public test operation/current-owned-file state,
not an implementation brief. Begin with a plan before edits.

Read only the public tester brief, public contract, approved fixture producer
plan, this document, and the test/fixture paths explicitly owned by that brief.
Do not read production, implementation briefs/reports, Git diffs, private review
notes or other coordinator status documents. No SQL inspection/editing.

## Artifacts and safe operations

- Current shared-coordinator public CLI artifact: `/home/btnt51/ai/opencode/rust/target/release/opencode-rust`,
  SHA-256 `e6f48df79f7bd21557ad56ca5a93a73dfc3e4ed91adfb95fbbf922fec0b75c9d`.
- Preserved qualified legacy producer: `/tmp/opencode-m3b-qualified`,
  SHA-256 `9daa52a1492d5c689ac9635a73c5de0cb131eb5fbbd0d3bcb73291ebe8203599`.
- Bun `/home/btnt51/.bun/bin/bun`; bridge host
  `/home/btnt51/ai/opencode/rust/bridge-host/main.ts`.
- Run from `rust/`. Public commands: `cargo test --locked --offline -p
  opencode-rust --test m3c_coordinator`; `PYTHONPATH=e2e python3 -m unittest -v
  test_m3c_execution` and explicitly selected owned retained cases.
- Root currently owns Cargo/native runs and sends sanitized public results.
  Request a run after changes; do not duplicate runs. Own-file syntax checks and
  `rustfmt --edition 2021 rust/cli/tests/m3c_coordinator.rs` are permitted.
- Use synthetic loopback providers, temporary profiles and unique logs. No
  external models, credentials or user data. Never end a turn with a live producer.
  Root owns Git staging/commits; preserve other writers' changes.

## Current owned-test tasks

1. The generic coordinator and16 public tests are committed as `a12c1c5aa0`.
   Warning-free root tests/Clippy and affected review passed. Keep this target
   frozen unless a public regression requires a new owned correction.
2. The JSONL/HTTP legacy split has run. Seven of nine methods passed initially;
   after analyst-confirmed accounting/attempt expectation corrections, affected2
   passed in119.405s. Current M3C module also needs ninth intent-resume coverage.
3. Retained observer/capacity group last ran28 cases:22 passed,5 failed,1 error.
   Approved public corrections distinguish initial observer roots from preexisting
   roots, correlate SSE records exactly, allow command replies while forbidding
   new events after rejection, accept queued HC reservations and release held
   providers before collecting settlement-waiting resume replies.
4. Correct recovery HTTP empty-observer/pending-input expectations and preserve
   m2a/1 readiness for the explicitly frozen old M3A producer only. Current
   candidate readiness remains m2a/2. Do not change M2G based on an assumed inbox
   schema change: Session history and inbox.list have distinct public schemas.
5. Add public coverage for ninth intent-creating resume rejection before intent,
   independent input wake continuing beyond a bounded observer, and recovery
   HTTP join registration through the approved eight-waiter BUSY witness.
6. Root runs affected cases, then the full required native/retained suites.
   Preserve unrelated limits, idempotency, provider/tool/accounting/authentication
   assertions. Syntax-check and freeze owned paths with hashes before runs.

## Existing opaque fixtures

All four were produced via the preserved legacy public CLI. Frontier artifacts
passed both exhaustion and continuation qualification on untouched copies. Do
not regenerate them unnecessarily. New-artifact compatibility tests remain needed.

| File under rust/e2e/fixtures | SHA-256 |
| --- | --- |
| m3c-m3b-physical.sqlite | f2dc152c419975b8b2d3f85e11f1b62617f513a041e55185d39052224f53d0ad |
| m3c-m3b-logical.sqlite | fd64170e5d9ae59c5a44f628f7525ce4dd0e94fc2ed692ea0d92bede84a017dc |
| m3c-m3b-frontier-physical.sqlite | c0f6b5f4ca0889a13b6f05721a789a6b3bfc64c31ed934a3b0fa8e0a59bf4cd7 |
| m3c-m3b-frontier-logical.sqlite | 9609063ae9015c01b53af4d3cecc4b36fc6cd748d94a00ce5704a2f32f554df6 |

Keep exact public terminal, history, request counts, original drain ID and
bounded continuation/exhaustion predicates from the approved producer plan.

## Startup recovery observations (v1.2 clarification)

HTTP SSE is live-only and has no replay; serve stdout is readiness-only. Recovery
may emit startup events before an HTTP client subscribes. Preserve startup event
assertions through the public JSONL agent on fresh opaque fixture copies: keep
stdin open, direct stdout from process creation into a unique regular file, and
collect complete records from byte zero including post-ready records. Retain
partial trailing lines. Require m2a/2 readiness and separate event/reply queues.
Regular-file capture avoids backpressure from the large observer identifier.

Retain HTTP legacy checks on separate fresh fixture copies. Hold provider responses
until SSE connected, then assert subsequent terminal/observer events, requests,
accounting and durable history. Exhaustion must retain completed-root history and
pending queue, issue zero provider requests and remain inert on reopen; its startup
recovery.failed and drain.stopped predicates are checked through JSONL. No startup
assertion is removed, no SQL inspection or additional stdout API is introduced.
