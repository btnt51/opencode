# M3D shared logical-Step recovery — public tester brief v1.5

Planning only; do not begin until coordinator acceptance and frozen M3C
qualification complete. Requirements **M3D01–08**; use the
[public interface schedule](rust-m3d-public-contract.md) and retained M3A/B/C
public contracts. Plan first. No production inspection/private introspection.

**M3D01–02.** Exercise exported `run_step` through public drivers and real
JSONL/HTTP commands. Retries, continuations and immediate rebuilds retain
Step/allowance. Every admitted Physical Attempt increments counters. Ten
scheduled recovery decisions are shared per Step; immediate rebuilds count
separately. A new Step refreshes allowances.

Examples:

- HTTP503 → partial text/EOF → successful text: one Step, three Physical
  Attempts, two scheduled recoveries.
- Completed echo → partial second-Step text/EOF → success: two Steps, three
  Physical Attempts; echo executes once.
- One immediate rejection rebuild plus ten scheduled recoveries permits twelve
  Physical Attempts, subject to independent root cap.

**M3D03.** Assert specified failed/synthetic history shapes, distinct assistant
IDs, exact continuation text and request ordering. Next request contains settled
partial output, linked tool results where applicable, then synthetic user text.
No dangling calls, duplicated committed results or synthetic messages.
Incomplete tool arguments never execute.

**M3D04.** Cover veto/enable/delay, invalid-delay fallback, callback
ordering/provider filtering, output gates, header/hint rules, exhaustion and
per-attempt deadlines. Caller cancellation/deadline, storage,
malformed/unsupported protocol and limits cannot be enabled by plugins.
Require callback cleanup before return. Noncommit Ok/Err plus observed
cancellation yields Interrupted; noncancelled Err yields unchanged DriverFailed.
Commit Err always yields unchanged DriverFailed; commit Ok plus cancellation
yields Interrupted. No subsequent callback/action after the terminal outcome.

**M3D05.** Callbacks cover immediate rejection/rotation, repeated rejection,
successful/unavailable/failed overflow recovery, mixed allowances and
cancellation. Native Chat tests cover genuine provider outcomes only; no native
Responses/WebSocket/compaction assertion.

**M3D06.** Qualify unchanged Promise/Effect retry plugins through CLI defaults
and Session overrides. Assert scope, provider filtering, instance isolation,
ordered mutations, cleanup and invalid-input errors. Preserve legacy echo.

**M3D07.** Kill/reopen during held request, settled continuation backoff and
subsequent synthetic admission. Assert preserved counters/deadline/history, no
duplicate synthetic message and discarded uncommitted fragments. Interrupt
during backoff starts no further attempt. Exercise old opaque profiles and
configuration-mismatch protection.

**M3D08 — Ownership/operations.** Own only `rust/cli/tests/m3d_step.rs`,
`rust/e2e/test_m3d_recovery.py`, `rust/e2e/fixtures/m3d/**`. Use stdlib loopback
providers, temporary databases and synthetic credentials; no external calls/user
databases. Root supplies absolute OPENCODE_RUST_BIN/OPENCODE_BUN/OPENCODE_BRIDGE_HOST.

From `rust/`:

```sh
cargo test --locked --offline -p opencode-rust --test m3d_step
PYTHONPATH=e2e python3 -m unittest -v test_m3d_recovery
```

Root owns full/background runs. No execution during frozen qualification.
Report command, executable identity, completed log, exit, count and duration.

## Execution-only amendment — v1.3

After coordinator acceptance of the contract and public test plan, test writing
may begin exclusively in `/tmp/opencode-rust-continuation`, created from
`65fc91ef94`. This supersedes the blanket qualification-only writing start gate.
Exclusive write ownership remains the three paths above; no production, brief or agent-setting edits. Preserve other agents' work.

Until frozen root jobs56190 and18950 are terminal, allow source/test-file edits
and authorized read-only inspection only. No builds, tests, fixture production,
host/runtime execution or dependency installation. Do not modify original
worktree inputs, runtime or dependencies. Integration and acceptance still
require full M3C qualification and all M3D validation/review.

Tester may read the supplied retained public fixture producer plan and copy/hash
approved opaque old fixtures. Do not inspect/edit their database contents. This
grants no access to production, private reports or unrelated test helpers.

## Durable retry admission and invalid-delay amendment — v1.4

M3D02/07: qualify exact Deciding/RetryOffered public checkpoints from schedule
v1.2. Admission consumes one opportunity before hook. Resuming repeats same
ordinal/proposal/fallback without another provider attempt, counter increment or
new fallback selection. Repeated dispatch is allowed, duplicated committed
assistant/tool history is not. RecoveryScheduled resumes saved deadline without
hook replay. Cancellation observed after successful admission prevents dispatch;
failed commit remains DriverFailed even with cancellation.

M3D04: unchanged plugins enabling a false proposal with NaN, either infinity,
negative or missing delay produce public host {decision:{retry:true,delay:null}}.
Native uses saved fallback; null is not zero. Cover valid zero/fractional values
and veto. Direct Rust drivers with invalid delay use same fallback.

Use controlled public drivers for exact transitions. Native crash case: hold
plugin hook after observing input, kill/reopen, assert same hook ordinal,
unchanged Physical Attempt count and unduplicated committed history. Hook side
effects may repeat; never assert exactly-once execution. No production access
is added; existing isolated ownership/execution restrictions remain.

## Retry cancellation and public testcase amendment — v1.5

M3D04/06/07: qualify exact session.retry.cancel from public schedule v1.3. Hold
Effect hook, observe public entry, cancel, require finalizer marker before original
failure and acknowledgement. Reuse same handle/registrations. Independently
interrupt native retry; await matching settlement before no-next-request checks.
Cover typed string/integer/empty IDs, malformedfields, equalcontrol/targetIDs,
unknown/completed/nonretry/repeated targets, control responsiveness while busy,
original-before-ack and one original reply. Promise held work must be released
cooperatively; no invented cancellation parameter or automatic interruption.
Use bounded waits and retained supervision expectations.

Use [public testcase corrections](rust-m3d-public-test-corrections.md) for SSE
frames, recovery counts, terminal barriers and remaining acceptance cases.
Ownership, no-production-inspection and commands unchanged. Qualified M3C lifts
obsolete execution freeze; coordinate actual runs with root.
