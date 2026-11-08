# M3C execution joining and coalesced wakes

2026-11-08: implementation candidate present; qualification incomplete.
Baseline M3B is qualified and committed as `27691cd394`. Approved v1.2:
[implementation brief](rust-m3c-implementation-brief.md),
[public tester brief](rust-m3c-tester-brief.md),
[public contract](rust-m3c-public-contract.md), updated in `33c7d9f488` (original v1.1: `9ca384c728`).

Production changed five paths: `rust/cli/src/lib.rs`, `session_execution.rs`,
`agent.rs`, `agent/execution.rs` and `serve.rs`. The implementer reports production
formatting, locked/offline check, Clippy with warnings denied and release build
passed; no manifest/lock changes. Root separately checked the library. Independent
tests and review remain gates.

## Current independent evidence

- Generic coordinator component independently qualified: 16 tests passed in0.08s,
  no warnings, `/tmp/m3c-component-final-tests.log`; targeted locked/offline Clippy
  with warnings denied, library check and workspace formatting check passed.
  Canonical root `bun run check` passed (35/35 cached typecheck tasks, lint clean),
  `/tmp/m3c-component-bun-check.log`. Affected independent review approved the
  component and its final warning fix; no remaining component defects reported.
  This component is an independently committable partial delivery, not native
  acceptance. Test SHA-256:
  `e5e5c807ce931d25e7db761bae5fe395af542b9175a2816af5f1e62d86b200f7`.
- Shared-coordinator native candidate: initial9 tests completed in177.490s,
  4 passed and5 failed; `/tmp/m3c-shared-native-root-r1.log`. Correcting the
  interrupt/resume provider response timing and wait-slot fixture count produced
  2 passing affected tests in20.172s, exit0,
  `/tmp/m3c-native-focused-r2.log`. Startup legacy event checks are being moved
  to JSONL capture while preserving separate HTTP durable/terminal checks;
  SSE has no replay, so startup events cannot be assumed after subscription.
- Observer/capacity retained group: 28 tests completed in335.222s, 17 passed,
  10 failed and1 errored, exit1; `/tmp/m3c-retained-observer-capacity-r2.log`.
  Analyst is separating obsolete assertions from defects: observer reply/event
  ordering, root delivery counts, history rejection, lifecycle event correlation,
  queued capacity, promotion correlation and shutdown staging. No full acceptance.
- Root independently ran workspace/all-targets locked/offline Clippy with warnings
  denied and release build; both passed (release unchanged SHA below).
- Correction round: analyst confirmed preserved drain reply ordering and idle
  first-batch history preflight defects. Production owner corrected both;
  FIFO ordering and close-all-sessions regressions passed (2 tests,24.430s,
  `/tmp/m3c-drain-order-fix-r1.log`). Root then passed workspace formatting,
  locked/offline check, all-targets Clippy-Dwarnings and workspace tests
  (16 integration tests,0.08s), `/tmp/m3c-corrected-workspace-tests.log`.
- New JSONL/HTTP legacy split run: 9 tests,131.076s,7 passed,1 failure,1 error,
  `/tmp/m3c-native-legacy-jsonl-r2.log`. Analyst reconfirmed two expectation
  errors: next frontier recovery attempt2 (capture already consumed attempt1),
  and physicalAttempts required only in logical mode. Both fixtures corrected;
  affected2 rerun passed in119.405s, exit0,
  `/tmp/m3c-legacy-affected-r3.log`. This covers held-root and bounded-frontier
  continuation in both accounting modes through both JSONL and HTTP. Retained28 rerun completed in383.938s:22 passed,5 failed,1 errored,
  `/tmp/m3c-retained-observer-capacity-r3.log`. Analyst rechecked all six failures:
  wrong delivered counts in two distinct observer scenarios, unfiltered SSE
  correlation, command replies counted as forbidden events, obsolete HC capacity
  expectation and waiting for resume settlement before releasing the provider.
  No additional production defect was established by these results.
- Whole-M3C review is not approved yet. It confirmed shared native coordinator
  integration and approved independent fixture delivery (`942920be36`), but found
  retained fixture contradictions, an old-producer readiness regression and
  coverage gaps for ninth intent-creating resume rejection, independent wake
  continuation beyond observer completion and deterministic recovery HTTP joins.
  Analyst reconfirmed v1.2 unchanged; tester is correcting one consolidated batch.
  Required full native/retained qualification and affected review remain open.
- The native adapter now uses the shared Coordinator, replacing the first-pass
  independent execution engine. Review must verify this integration explicitly;
  passing callback tests alone does not qualify native behavior.
- Initial HTTP smoke: 2 tests,20.443s, exit1 (1 failure,1 error),
  `/tmp/m3c-public-smoke-root-r1.log`. The tester corrected late provider-response
  scripting and used the analyst's eight-waiter quota witness for join registration.
  The affected rerun passed: 2 tests,15.446s, exit0,
  `/tmp/m3c-public-smoke-root-r2.log`. No product change was needed.
- Two additional native cases passed in17.922s, exit0,
  `/tmp/m3c-native-controls-root-r1.log`: idle steer/input wake eligibility and
  command validation/unknown Session/forced empty-history behavior.
- Early Rust test compilation errors concerned owned test handle/await construction
  and were corrected before the passing callback run.
- Preserved CLI launch/cleanup group: 7 tests passed in27.569s, exit0,
  `/tmp/m3c-retained-launch-root-r1.log`. Other retained groups are not qualified
  yet; intentionally obsolete assertions are still being adapted.

## Preserved-boundary corrections after the wider retained run

- Four stable retained modules completed89 methods in860.832s:61 passed,
  22 failed and6 errored, `/tmp/m3c-retained-agent-http-inbox-steer-r1.log`.
  Analyst separated public harness adaptation from two preserved production
  defects: repeated cancellation of a same-Session tombstone and idle prospective
  initial-steer batch preflight before admission/update writes. Both source fixes
  are present; v1.2 requirements remain unchanged.
- Repeated-cancellation regression passed1 test in8.018s, exit0,
  `/tmp/m3c-cancel-idempotency-r2.log`. Root workspace formatting/check,
  all-targets Clippy-Dwarnings and workspace tests passed (16 tests,0.11s),
  `/tmp/m3c-preserved-boundaries-workspace.log`. Release identity below is current.
- Affected controls run passed5/7 cases in108.410s; its remaining two M2H
  fixtures were corrected. A subsequent3-case run passed independent input-wake
  continuation and queued HC correlation; its q2 resume returned PROVIDER_PROTOCOL.
  Analyst confirmed that outcome is correct for the text-only physical echo-once
  fixture; the test now preserves the original activation/idempotency assertions
  and expects that error. Logs: `/tmp/m3c-affected-controls-r4.log` and
  `/tmp/m3c-parallel-affected-r5.log`.
- Empty observer attachment passed1 test in8.147s, exit0,
  `/tmp/m3c-observer-empty-attach-r5.log`.
- Affected review found no further production defect and confirmed the three
  requested coverage additions. One M2H history assertion still needs the public
  two-field inbox shape (delivery belongs to inbox.list). Whole acceptance remains
  conditional on that correction and the required full suites.
- Root full29 observer/capacity and full9 native suites are in progress. A fresh
  public tester owns only the four stable retained modules under
  [public adaptation subbrief v1.0](rust-m3c-retained-tester-brief.md). No production
  source or private review material was forwarded to that tester.

## Latest complete native checks

- Full native M3C module:9 passed in288.257s, exit0, current releasee6f48d…,
  `/tmp/m3c-native-full-r4.log`. Includes both accounting modes and both
  transports for old active roots/frontiers, interrupt/resume, wake scope,
  joining, disconnect and rejected ninth intent-creating resume.
- Full observer/capacity group:29 methods in462.898s,28 passed and1 failed,
  `/tmp/m3c-observer-capacity-full-r6.log`. The sole failure expected delivery
  in a two-field Session-history inbox entry. After correcting only that public
  shape, the affected case passed1/10.755s, exit0,
  `/tmp/m3c-parallel-final-affected-r7.log`. Affected review confirmed the history finding resolved;
  this does not assert a new full29 green run.
- Adapted steering group:20 methods in214.706s,12 passed and8 failed,
  `/tmp/m3c-steering-adapted-r2.log`. Analyst rechecked all eight outcomes: no new production defect established;
  a public M2G correction batch preserves per-root budgets and event scopes. The run imported frozen e4d73…; a later
  added failed-period assertion changed source to550781… and still needs its
  own affected validation. Do not conflate those source identities.
- Three adapted retained modules (agent/HTTP/inbox,69 methods) are running on
  the same release. Full M3A/M3B and remaining retained qualification remain open.
  No whole-M3C or full Rust migration acceptance is claimed.

## Opaque old profiles

Preserved qualified producer `/tmp/opencode-m3b-qualified`, SHA-256:
`9daa52a1492d5c689ac9635a73c5de0cb131eb5fbbd0d3bcb73291ebe8203599`.
The approved public [producer plan](rust-m3c-fixture-producer-plan.md) governs
generation/qualification. Routine CI consumes committed copies only.

Held-root fixtures were observed running through that old CLI, SIGKILLed/waited
and copied opaquely. Both are32768 bytes, no sidecars:

- Physical: `f2dc152c419975b8b2d3f85e11f1b62617f513a041e55185d39052224f53d0ad`
- Logical: `fd64170e5d9ae59c5a44f628f7525ce4dd0e94fc2ed692ea0d92bede84a017dc`

Logical generation observed steps1/physicalAttempts1; physical observed steps1.
These are generation proofs, not new-candidate migration results. Separate old
bounded-frontier capture and both old-CLI exhaustion/continuation qualifications
passed for physical and logical profiles. Final opaque artifacts are172032 bytes:

- Physical frontier: `c0f6b5f4ca0889a13b6f05721a789a6b3bfc64c31ed934a3b0fa8e0a59bf4cd7`
- Logical frontier: `9609063ae9015c01b53af4d3cecc4b36fc6cd748d94a00ce5704a2f32f554df6`

Root inspected the structured qualification reports; new-candidate consumption
of these fixtures is still a required test, not established by old-CLI qualification.
Held-root/current-format
fixtures cannot substitute for it. No SQL inspection/editing.

## Historical first-pass identities (superseded)

- `lib.rs`: `f687b5beba673141050ed60da582dce79dd5afa43a817a2826ec29d2505aeff9`
- `session_execution.rs`: `df65968d43571a51cfc5e2b139ce6f720878f4db748e299ff3bcf21d7cb964a9`
- `agent.rs`: `a34b787b4881fd006d46fe03e14bf29de93508621d5e3200ac2d59ad9cbe6f86`
- `agent/execution.rs`: `2b2ac4c63d283c6036c0e8ac6a8e17aa05bf1c352fd9f6d031d745cc371a35b1`
- `serve.rs`: `5a5c7f29fbca4a4aa9df758009a5d64dde77b829e7b978f14798456b441e006e`
- Release: `9bd7733d686487ef9a2f8492973eaf1bbeba426bb251ae0a7400328d07384d0b`

Current shared-native release SHA-256:
`e6f48df79f7bd21557ad56ca5a93a73dfc3e4ed91adfb95fbbf922fec0b75c9d`.

Required: full native tests and opaque legacy qualification, intentional
retained-assertion updates, full Rust/Bun checks and independent review. No M3C
acceptance claimed. Full M0/M2/M3, continuation/compaction, instructions/jobs,
broad tools/providers/plugins, wire/client parity, real-data migration and release
remain open. No paid/external provider calls.
