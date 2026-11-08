# M3C execution joining and coalesced wakes — public tester v1.3

**Task/requirements:** M3C, **M3C01–07**. Receive only this brief, [M3C Public Contract v1.2](rust-m3c-public-contract.md) and referenced public contracts. Plan first; coordinator approval precedes dependent edits.

**M3C01:** Test the documented public Rust API for same-key joining, identical typed outcomes, independent keys, startup/cleanup/settlement ownership, dropped waiters, lazy registration and Send/Sync guarantees. Startup interruption may settle without a drain. Runs during ordinary failure settlement join that failure; stopping refusal requires accepted interruption.

**M3C02:** Verify scope/force arguments, input-over-steer coalescing, eligibility rechecks, late/failure-cleanup wakes and serialized successors. Joiners receive their own period's result.

**M3C03:** Cover interruption acknowledgment, captured settlement, complete idle waiting, old-wake clearing, fresh-wake survival and terminal-outcome preservation. Add retained-signal properties:

- Retain a signal from a drain that succeeds normally; after settlement and dropping coordinator handles, it remains false and `cancelled()` remains pending.
- Repeat for ordinary typed failure.
- After accepted interruption and full settlement, retained clones remain true and `cancelled()` completes.
- Interrupting a later period for the same key does not cancel an earlier normally completed period's retained signal.

Use bounded positive and negative waits. AwaitIdle never starts work.

**M3C04:** Test native schemas, versions, nullable/empty-history roots, eight-waiter quota, responsive controls, correlation, HTTP disconnect and JSONL shutdown. Use the approved public quota witness to establish HTTP join acceptance before releasing held work.

**M3C05–06:** Preserve observer, capacity/status, queued cancellation, recovery-priority, backoff, old-profile and opaque-frontier coverage. Run native and callback qualification; neither substitutes for the other.

**M3C07 — Ownership.** Tester may read/edit:

- `rust/cli/tests/m3c_coordinator.rs`
- `rust/e2e/test_m3c_execution.py`
- Intentional assertion/helper updates in `rust/e2e/test_m2a_agent.py`, `test_m2b_http.py`, `test_m2e_inbox.py`, `test_m2f_drain.py`, `test_m2g_steering.py`, `test_m2h_parallel.py`, `test_m3a_recovery.py`, `test_m3b_retry.py`
- Approved opaque `rust/e2e/fixtures/m3c-*` artifacts

Supersede only approved version/resume/capacity/prompt/interrupt/lifecycle/observer expectations. Preserve unrelated bounds, idempotency, tool linkage, retries, accounting, final allowance, recovery, history, authentication and transport limits.

Fixture writes require the approved exact producer plan and qualified M3B binary/hash. Routine CI consumes committed opaque bytes without old binaries, SQL inspection or skips.

No production reading/search/introspection. Use synthetic loopback providers and temporary profiles. From `rust/`:

```sh
cargo test --locked --offline -p opencode-rust --test m3c_coordinator
PYTHONPATH=e2e python3 -m unittest -v test_m3c_execution
```

Report actual exits/counts/durations/hashes; bound phase waits and await actual process death. No external calls/user data.


## M3C07 ownership amendment — v1.3

All v1.2 behavior and existing ownership remain unchanged. You may additionally
read `rust/e2e/test_m2c_live.py` and change only the readiness expectation in
`test_native_provider_cap_is_exact_and_default_is_unchanged` from `m2b/1` to
`m2b/2`. Preserve all price-cap, default-policy, max-steps1, tool-pair, persistence
and request-count assertions. Do not change the harness, fixtures, production or
other tests. Normative public contract remains v1.2; no behavior changes.

After coordinator authorization, focused public validation from `rust/` is:

```sh
PYTHONPATH=e2e python3 -m unittest -v -k test_native_provider_cap_is_exact_and_default_is_unchanged test_m2c_live
```

Root owns native runs and environment provisioning. Tester reports its plan first,
then the changed line, syntax result and frozen test hash. Root reports actual
command/exit/count/duration. Broader qualification remains coordinator-owned.
