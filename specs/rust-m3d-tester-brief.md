# M3D shared logical-Step recovery — public tester brief v1.2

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
