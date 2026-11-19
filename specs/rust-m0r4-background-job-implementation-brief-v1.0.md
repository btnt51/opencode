# M0.48.r04 background Job state lifecycle v1.0

Story 1-141. M0.44.r01–r08 accepted. No prior matching runtime Job start/progress/completion; stored fixture rows are insufficient. Two unchanged pinned Core tests are sufficient.

- **JB01** Public Job start/wait/background/pendingBackground and completeBackground. Process-local Info running/completed/error/cancelled. Progress here is observed running state; no discrete progress percentage or separate event stream.
- **JB02** Actual controlled Job starts; wait timeout0 sees running/timedOut. Release then completes with done and no timeout.
- **JB03** Background tracks one Job ID, recovery identity and generated notification ID, running marker after background, completed output retained until acknowledgement, then marker absent.
- **JB04** App graph actually builds Job and KV, uses in-process scripted work. Neither shell/subagent process nor actual Session notification is covered.
- **JB05** Pinned Core one exact two-case filter from job.test.ts, two passes zero failures. Proven shared SO runner, per test30s outer180s. One owned loopback scope.
- **JB06** Bind inputs/paths, exact test receipt, raw output identities, natural exit/reap/root cleanup and canonical35/35. Independent final review. No app/test source writes. Cancellation, recovery and faults separate.
