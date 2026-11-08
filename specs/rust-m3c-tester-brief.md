# M3C execution joining and coalesced wakes — public tester v1.1

**Task/requirements:** M3C, **M3C01–07**. Receive only this brief, [M3C Public Contract v1.1](rust-m3c-public-contract.md), and referenced public contracts. Plan first. Writers remain gated on coordinator authorization after M3B acceptance/commit.

**M3C01:** Through the public Rust API, hold startup, drain cleanup and settlement independently. Verify one owner for concurrent same-key runs, identical typed outcomes, independent keys, ownership throughout cleanup/settlement, and dropped waiters without execution cancellation. Unpolled operations register nothing. Verify Send+Sync handles and Send operation futures under the documented Tokio runtime.

**M3C02:** Verify force/scope arguments, input-over-steer coalescing, final rechecks and serialized successors. Include successful work, failure cleanup and settlement wakes. A joined run returns its period's outcome while a successor remains held.

**M3C03:** Distinguish acknowledgment, captured settlement and complete idle waiting. Cover repeated/idle interruption, settlement-window interruption, clearing old wakes, retaining fresh cleanup wakes and preserved outcomes. AwaitIdle never invokes work. Native interrupt-with-resume handles retained steers while queued work remains parked.

**M3C04:** Exercise exact schemas over JSONL and authenticated HTTP. Hold eight wait commands, prove control/admission responsiveness, and reject a ninth before intent registration. Verify correlation with repeated numeric/string IDs, HTTP disconnect slot release without intent cancellation, JSONL EOF/signals shutdown, nullable roots, forced empty history and unknown Sessions.

**M3C05–06:** Cover running/pending observer attachment, existing/nullable-root and promotion exclusions, empty completion, limits, failure at zero, observer CONFLICT, independent intent continuation, capacity/status distinctions, queued cancellation, recovery priority, backoff/shutdown and old physical/logical profiles.

**M3C07 — Ownership.** Tester may read/edit its owned harness:

- New `rust/cli/tests/m3c_coordinator.rs`
- New `rust/e2e/test_m3c_execution.py`
- Intentional assertion/helper updates in `rust/e2e/test_m2a_agent.py`, `test_m2b_http.py`, `test_m2e_inbox.py`, `test_m2f_drain.py`, `test_m2g_steering.py`, `test_m2h_parallel.py`, `test_m3a_recovery.py`, `test_m3b_retry.py`
- Necessary opaque `rust/e2e/fixtures/m3c-*` artifacts

Intentionally superseded expectations: old readiness versions; immediate/one-item resume; same-Session resume BUSY; capacity rejection of recorded starts; prompt's former BUSY/default-queue behavior; interrupt-null replies; root-only lifecycle/status; and bounded-drain behavior inconsistent with observers.

Preserve unrelated bounds, first-admission idempotency, tool linkage, provider/retry classification and timing, physical/logical budgets, final-allowance behavior, recovery compatibility/accounting, committed history, authentication and transport limits. Update helpers to the new contract; do not weaken preserved assertions.

Submit the exact fixture producer plan for approval **before fixture writes**: qualified M3B executable/hash, public launch/commands, fixed endpoint/project settings, held request/crash point, capture/hash procedure and recovery expectations. Generate through that preserved binary only; no SQL inspection/editing. Routine CI consumes committed opaque bytes without an old binary or skips.

No production reading/search/introspection. Use synthetic loopback providers, temporary profiles and absolute environment paths. From `rust/`:

```sh
cargo test --locked --offline -p opencode-rust --test m3c_coordinator
PYTHONPATH=e2e python3 -m unittest -v test_m3c_execution
```

Report completed exits/counts/durations/hashes. Await real terminals and process death. No external calls/user data.
