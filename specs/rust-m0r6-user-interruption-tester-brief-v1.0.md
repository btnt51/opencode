# Public acceptance brief v1.0 — 1-144 / M0.45.r06

- **UI01 — UI-TERMINAL**. In “interrupts a blocked step without local tool execution”, public Session interrupt stops the active blocked run with interruption-only failure. Exactly one model request.
- **UI02**. Final context includes User “Interrupt provider” and assistant finish error type aborted with “Step interrupted”. Durable step.failed is present.
- **UI03 — UI-IDLE**. In “does nothing when interrupted while idle”, interrupt returns false. A later ordinary run carries no stale user-interruption reason.
- **UI04 — UI-OWNER**. In “interrupts active execution and clears its pending wake”, active interrupt returns true. Both callers are interrupted, awaitIdle succeeds, active set becomes empty, reason is user and precisely one drain executes.
- **UI05**. Coordinator runs the three named unchanged tests in one pinned batch with 30s per-test and 180s outer bounds. Verify three passes, zero failures, exit0, reap, private loopback and owned-root cleanup.
- **UI06**. Inspect public receipt cases, argv, cwd, identities, cleanup, and canonical and review outcomes. The runner and coordinator are distinct selected cases. Claim release and restart are separate.
