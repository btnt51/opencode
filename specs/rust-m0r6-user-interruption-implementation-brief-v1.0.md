# Implementation brief v1.0 — 1-144 / M0.45.r06

- **UI01**. Exact unchanged pinned Original Core runner “interrupts a blocked step without local tool execution” invokes public Session interrupt while the provider blocks. Interruption-only run result and exactly one request.
- **UI02**. Same run retains the original User message and terminal assistant error type aborted, “Step interrupted”, plus durable session.step.failed.1.
- **UI03**. Exact coordinator “does nothing when interrupted while idle” returns false and a later run has no stale user reason.
- **UI04**. Exact coordinator “interrupts active execution and clears its pending wake” returns true, interrupts both joined callers, reaches idle with no active owner, records reason user, and executes one drain despite the pending wake.
- **UI05**. Pinned baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, Bun1.4.2, test/session-runner.test.ts and test/session-run-coordinator.test.ts. Select the three exact cases in one batch with 30s per test and outer180s. Require 3/3, exit0, reap and private owned-root cleanup.
- **UI06**. Store unchanged identities and scoped test receipts in specs/evidence/rust-m0r6-user-interruption/. Canonical check and independent review precede acceptance. M0.45.r01 is accepted. Existing process-loss evidence uses different interruption causes. No production or test edits.

This composes Core runner and coordinator observations. Durable claim release, public HTTP routing and restart each have separate qualifications.
