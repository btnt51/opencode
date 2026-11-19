# Public Job cancellation receipt v1.0

Story 1-147/M0.48.r05. Read-only approved binding and receipt. Source and raw logs opaque. No runtime by auditor.

- **JC01** Source cancel returns Info or undefined. Observed targets are waiter's cancelled status and cancelled background marker.
- **JC02** JC-WAITER `ignores an obsolete callback after a cancellation waiter starts a same-ID replacement`. Cancelled original awaited, replacement starts same ID, stale callback has no effect, release completes replacement output and finalizer.
- **JC03** JC-MARKER `persists backgroundAll ownership before releasing a blocked subagent`. Same notificationID in running and cancelled markers, separate acknowledgement; controlled in-process work.
- **JC04** Exact single `bun test --timeout 30000 --test-name-pattern FILTER test/job.test.ts`, filter joins exact names by |. 2 pass, 0 fail and other tests may skip.
- **JC05** Actual pinned Core/Bun version, stable inputs and private loopback; natural exit0/reap without signal/timeout, owned-root removal.
- **JC06** Matched argv/cwd/test and lifecycle/output hash evidence and canonical35/35. No direct return outcome beyond source schema, actual external subagent, restart or all races claim.
