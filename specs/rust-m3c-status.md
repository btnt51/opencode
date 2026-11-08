# M3C execution joining and coalesced wakes

2026-11-08: experimental M3C01–07 accepted after full frozen qualification and
independent final review. The Rust migration is not complete.

Baseline M3B is qualified in `27691cd394`. The shared coordinator and its
16 public integration tests are committed in `a12c1c5aa0`; qualified opaque
legacy recovery profiles are committed in `942920be36`.

Current requirements: [implementation brief v1.3](rust-m3c-implementation-brief.md),
[public tester brief v1.3](rust-m3c-tester-brief.md), and normative
[public contract v1.2](rust-m3c-public-contract.md). The v1.3 amendment only
permits the retained HTTP readiness assertion to expect `m2b/2`.

## Reviewed implementation

The native JSONL and HTTP adapters now use the shared production Coordinator for
Session runs, coalesced wakes, interruption and settlement. This checkpoint also
preserves admission/reply ordering, idle initial-batch history preflight and
same-Session cancellation idempotency. Startup notice overflow now terminalizes
the recovered active root before releasing its execution claim.

Independent source and affected-test review found no unresolved findings. The
last review confirmed exact successor promotions, original-root limits and
live-only SSE recovery assertions. Full-suite qualification has now completed as recorded below. Production ownership remained separate from public test ownership.

## Actual validation

Current release SHA-256:
`92f847ab5ec23bb2488d2e2e60bf4f7cec791f590e0da26fb0c939ec6b913701`.

- Workspace formatting, locked/offline check, all-target Clippy with warnings
  denied, workspace tests (16 integration tests) and release build passed.
- Canonical root `bun run check` passed: lint clean, 35/35 typecheck tasks.
  Log: `/tmp/m3c-bun-final-check.log`.
- Bridge-host, legacy-plugin, bootstrap, baseline tools, Node-capture helper,
  assembled HTTP probe and live-harness typechecks passed. Bootstrap, inventory,
  behavior and HTTP-reconciliation checks passed.
  Log: `/tmp/m3c-static-ci-checks.log`.
- Production TUI and Node plugin proofs: 8 passed in 26.57s with installed Node
  v24.21.0 on PATH. Log: `/tmp/m3c-tui-plugin-proof-node-r2.log`.
- Current-release four corrected recovery cases passed in 106.964s, including
  exact notice-byte boundaries and physical/logical per-root limits with
  successors. Log: `/tmp/m3c-recovery-boundaries-affected-r2.log`.
- After restoring exact successor-promotion and original-root coverage, the two
  affected recovery cases passed in 41.545s.
  Log: `/tmp/m3c-recovery-successor-coverage-r3.log`.
- Retained native-provider readiness/cap case passed in 17.780s on this release.
  Log: `/tmp/m3c-live-readiness-affected-r2.log`.

The following wider runs used the preceding release
`e6f48df79f7bd21557ad56ca5a93a73dfc3e4ed91adfb95fbbf922fec0b75c9d`.
They are retained evidence, not a single full green run on the latest release:

| Scope | Actual result | Log under /tmp |
| --- | --- | --- |
| Foundation, bridge, bootstrap | 143 passed, 1645.911s | m3c-bridge-bootstrap-full-r1.log |
| Native M3C, including opaque legacy profiles | 9 passed, 288.257s | m3c-native-full-r4.log |
| Observer/capacity | 28 passed, 1 failed; corrected case then passed | m3c-observer-capacity-full-r6.log; m3c-parallel-final-affected-r7.log |
| Agent/HTTP/inbox | 68 passed, 1 failed; corrected HTTP coverage subsequently passed | m3c-agent-http-inbox-adapted-r2.log |
| Steering | 12 passed, 8 failed; corrected affected cases subsequently passed | m3c-steering-adapted-r2.log; m3c-steering-affected-r3.log |
| Preserved strict HTTP event ordering | 3 passed, 40.836s | m3c-http-ordering-preserved-r6.log |
| Recovery/retry | 58 passed, 3 failed, 1 error; four corrected cases passed on current release | m3c-recovery-retry-full-r1.log |
| Live harness | 31 passed, 1 failed; corrected readiness case passed on current release | m3c-live-harness-fixtures-r1.log |

## Remaining qualification and migration

Full frozen qualification started on commit `1fec5306dd` using the current
release above. All 21 Python test modules are included in two independent jobs:
foundation/bridge/bootstrap/live-harness/native M3C, and
agent/HTTP/inbox/drain/steering/parallelism/recovery/retry. Logs:
`/tmp/m3c-frozen-1fec-foundation-live-native.log` and
`/tmp/m3c-frozen-1fec-agent-recovery.log`. The foundation/bridge/bootstrap/
live-harness/native M3C job completed with exit0: **184 tests passed in3109.302s**
on the current release. This includes all opaque legacy-profile compatibility
cases. The agent/HTTP/inbox/drain/steering/parallelism/recovery/retry job also
completed with exit0: **180 tests passed in4031.102s**. All **364 Python tests**
passed against one frozen current release; source/test/binary hashes remained
unchanged. Both jobs are terminal and the runtime/build freeze is lifted.
Final independent review approved experimental M3C01–07 acceptance; all prior
findings are resolved and no new qualification gaps were reported.
A local hash manifest covers production Rust
sources, public tests and the executable. Do not rebuild or edit their inputs
until both jobs terminate (now satisfied). Read-only planning proceeded during
the freeze; M3D validation may now begin in its isolated worktree.

The required full native and retained suites passed against the frozen current
release/tests. This accepts the experimental M3C contract only, not full M0, M2,
M3, broad plugin/provider parity or release readiness.
Opaque legacy producer/profile identities and capture rules remain in the
[fixture producer plan](rust-m3c-fixture-producer-plan.md) and
[tester operations](rust-m3c-tester-operations.md); no SQL inspection/editing.

Continuation/compaction, instructions/jobs, remaining M0/M2/M3 requirements,
broad tools/providers/plugins, full V2 wire/client parity, real-data migration and
release remain open. Agent collaboration and subagent Git workspaces remain
post-migration work as recorded in the migration plan. All validation here used
synthetic local providers; no paid/external provider calls or user data.
