# M3A-WAITERS implementation brief v1.0

Stabilize managed-recovery waiter qualification without changing behavior.
WAIT01–04 preserve M3A recovery and M3C04/06 public semantics. The failed full
run and unchanged focused pass support a timing-sensitive fixture diagnosis;
no production defect is established. The full run remains failed evidence.

Ownership: retained tester owns only `rust/e2e/test_m3a_recovery.py`.
No production, other test, dependency or frozen-artifact writes.

- WAIT01: Add optional `Serve.timeout_ms`, default5000. Only
  `test_http_recovery_busy_controls_and_named_interrupt` uses60000 for both seed
  and recovered server and enables existing `Provider.release_only`. Preserve
  other cases' defaults.
- WAIT02: Hold provider responses explicitly. Before capacity assertions,
  observe matching recovered root text.delta and running public history. One
  joined resume plus seven awaitIdle requests fill eight process-wide wait-command
  slots; awaitIdle on another known idle Session gives409/BUSY when full. Confirm
  the recovered root is still running at that witness.
- WAIT03: Named interruption returns200 `{interrupted:true}`; matching root and
  same period settle interrupted/user with null code. Resume501 returns409
  INTERRUPTED; seven correlated awaitIdle replies return200/null. Preserve exact
  inbox, recovery accounting and absence of additional provider requests.
- WAIT04: Bound waits, keep waiter connections alive through witness/interruption,
  release gates and join threads on all outcomes. No blind sleeps, changed
  production limits or weakened disconnect/join coverage.

`session.awaitIdle` requires inherited `sessionID`; additional fields:none means
no extra options. It waits for that Session; outstanding waiter quota is process-wide.

Require approved plan, syntax check, root focused execution, affected review and
fresh full retained qualification. Report artifact/hash, exits/counts/duration.
