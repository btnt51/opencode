# M0.48.r05 Job cancellation v1.0

Story 1-147. M0.48.r04 accepted. Two unchanged pinned Core tests are sufficient. No new fixture or production/test changes.

- **JC01** Source public cancel returns Info or undefined. Running work is cancelled and waiters see cancelled Info. Historical get after cancellation can consume the process-local entry.
- **JC02** Running original cancellation waiter sees cancelled and starts same-ID replacement. Old callback leaves replacement running, its finalizer has yet to run. Controlled release completes replacement output and finalizes it.
- **JC03** BackgroundAll marker moves running→cancelled and retains its notificationID. Acknowledgement is separate. Controlled Job type is subagent metadata, not an actual external Session/model.
- **JC04** Exact two-case filter in pinned Core job.test.ts, one Original Bun batch, 2 pass 0 fail. Use existing SO wrapper.
- **JC05** Actual app Job/KV, owned root, private loopback, per-test30s outer180s, natural exit/reap/cleanup.
- **JC06** Bound exact inputs/cwd/log digests and canonical35/35, independent review. Direct cancel-return type source-derived. No new repeat/unknown cancel, restart or broad race claim.
