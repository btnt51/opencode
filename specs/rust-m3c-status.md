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
- Shared-coordinator native candidate: 9 tests completed in177.490s, 4 passed,
  5 failed; `/tmp/m3c-shared-native-root-r1.log`. Failures concern interrupt/resume
  provider scripting, wait-slot counting and three legacy-profile event observations.
  Fixture/product attribution and corrections are pending. This is not acceptance.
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
`ac18552c302a5b25a662bf0c8e7e8ae86e505bf7a9eab6b0b2ca872da971ddd6`.

Required: full native tests and opaque legacy qualification, intentional
retained-assertion updates, full Rust/Bun checks and independent review. No M3C
acceptance claimed. Full M0/M2/M3, continuation/compaction, instructions/jobs,
broad tools/providers/plugins, wire/client parity, real-data migration and release
remain open. No paid/external provider calls.
