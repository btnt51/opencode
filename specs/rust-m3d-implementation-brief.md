# M3D shared logical-Step recovery — implementation brief v1.2

Planning only. Implementation starts after coordinator acceptance and completion
of frozen M3C qualification. Requirements **M3D01–08**; the accompanying
[public interface schedule](rust-m3d-public-contract.md) is normative.

**M3D01 — Shared production boundary.** Export the scheduled Rust interface and
integrate the actual logical native runner through `run_step`. Callback tests
and native execution use the same orchestration. Native adapters own protocol
decoding, history lowering and tool settlement; no second recovery loop.

**M3D02 — Accounting.** Preserve logical Step/agent allowance across scheduled
retries, post-output continuations and immediate rebuilds. Ten scheduled recovery
opportunities are shared within a Step. Immediate rejection/overflow rebuilds
consume Physical Attempts without consuming schedule allowance. Persist counters,
recovery flags and deadlines before dependent work. Preserve independent
root/restart limits and physical-mode behavior.

**M3D03 — Durable continuation.** Settle failed output and recognized tools before
continuing. Completed valid echo calls use the existing JS transformation;
incomplete arguments receive the scheduled sanitized result without execution.
Atomically checkpoint settlement and subsequent recovery stage. Wait before
admitting the exact synthetic continuation message, reload history and use a new
assistant ID. Never promote steers between attempts. Discard uncommitted crash
fragments.

**M3D04 — Policy/hooks.** Preserve M3B native classification/scheduling, amended
by scheduled post-output behavior. Route unchanged V2 `session.retry` plugins
through selected instance/Location. Preserve mutable decision, ordering,
filtering and cancellation. Terminal infrastructure/protocol failures and
overflow bypass hooks. Await noncommit cleanup; observed cancellation at
completion returns Interrupted even after callback error. Always await commit;
its error returns DriverFailed unchanged despite cancellation. Successful commit
then observes cancellation before any subsequent action. Never drop commit.

**M3D05 — Typed recovery.** One immediate full-context recovery and one successful
overflow-compaction recovery per Step. Rotation is explicit. Repeated rejection
uses ordinary provider policy with default false proposal; hooks may permit
scheduled retry. Native Chat must not invent rejection metadata or compaction.

**M3D06 — Instance selection.** Implement approved CLI flags, additive per-Session
selection, persisted selection and host retry dispatch. Reuse instance/Location
lifecycle; no process-global retry registry. Preserve no-flags legacy behavior
and transformed echo. Document unsupported domains.

**M3D07 — Compatibility.** Keep `m2a/2`, `m2b/2`, command/event envelopes. Add
specified history annotations. Missing recovery fields mean unused allowances;
absent plugin selection means legacy. Preserve old configuration-mismatch rules.
Failed/synthetic history changes apply only to logical execution.

**M3D08 — Delivery.** Production writes: `rust/cli/src/**`,
`rust/bridge-host/**`, necessary pinned manifests/lock, narrowly required host
integration under `packages/core`/`packages/sdk`. Coordinator owns contracts/docs;
tester owns dedicated tests/fixtures. No unrelated domain expansion.

Dependencies: qualified M3C and existing bridge lifecycle. This closes Step
recovery within R3; Instructions, actual compaction strategies/checkpoints,
native Responses/WebSocket adapters, controls/movement, jobs, full Session
metadata and remaining plugin domains remain separate obligations.

Require the public acceptance matrix, retained suites with explicitly superseded
logical assertions, Rust1.85.1 fmt/locked-offline check/Clippy/tests/release,
canonical root `bun run check`, affected host typechecks and independent review
verifying native use of `run_step`. Report actual results/unresolved defects.
