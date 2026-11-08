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
  SHA-256 `735c6aeb1c8ce28c9f2d5eee3b6194d3c960977243c3de19ee1a515f210512b3`.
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

1. The callback module previously passed13 tests; its warning cleanup and bounded
   phase-wait audit are complete. Add the v1.2 retained-signal properties and
   accepted captured-settlement/unpolled-operation/cancellation-waiter coverage
   under the approved updated plan. Preserve existing assertions, format only
   the owned file, then return frozen SHA and coverage map for component review.
2. Four HTTP cases and seven CLI launch/cleanup cases passed on the first artifact.
   Continue full M3C04–07 coverage and requalify it on the next compiled artifact;
   these smoke cases are not full qualification.
3. Applied M2F fixture corrections still need affected validation: correlate observer events because
   an existing root's execution.started can precede drain.started; supply queued
   eligible work before attaching an observer intended to watch failure at zero
   deliveries (an initially empty observer stops empty); specify distinct prompt
   content explicitly because the owned enqueue helper defaults to text hello.
4. Revalidate the consistently adapted new capacity scenario. Its accepted prompt c1
   remains a pending steer while capacity is full, alongside the explicitly
   queued parked item. An old assertion expecting only parked is obsolete under
   prompt admission and reservation rules. Current method name is
   test_distinct_session_prompt_queues_when_period_capacity_is_full.
5. Finish all native capacity, observer, wait/disconnect, correlation, shutdown,
   recovery and legacy fixture tests; preserve unrelated bounds and existing
   provider/tool/accounting/authentication assertions. Only explicitly superseded
   v1.1 expectations may change.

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
