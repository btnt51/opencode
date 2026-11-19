# Implementation brief v1.0 — 1-150 / M0.45.r08

- **RP01**. Rebind accepted Original M0G G03 actual SIGKILL/exit137 before provider bytes, same-DB automatic recovery and terminal reopen. Archive SHA ad7128f05a32186cca1ae11b0f94c04663fee6fea9452246d511724450797302. Verify archived exit/cleanup and public identities.
- **RP02**. Reuse accepted exact CL-COMPLETE Original case from M0.45.r07. Natural completion relinquishes its claim. Shutdown preserves a different durable claim with the process-local coordinator inactive.
- **RP03**. Exact Original “counts every resume durably and never consumes the claim it recovers”. During recovered drain, claim true/counter1. After shutting down scope, same claim/counter.
- **RP04**. Exact “terminalizes a turn that exhausts its resume budget instead of crash-looping”. Configured max2 with stored2 triggers terminal aborted on the next recovery, no drain, claim absent/counter0. Default10 is a pinned source contract.
- **RP05**. Exact “resumes each claimed Session at most once” and “the sweep leaves Sessions already draining in this process untouched”. One run and notice per claimed Session, terminal resets, repeat sweep adds no work. Active same-process drain keeps its claim/counter0 and no restart notice.
- **RP06**. Select four exact cases in pinned Core test/session-execution.test.ts with Bun1.4.2, 30s each and outer180s. Bind identities, counts, archives, separate source-derived default, natural exit and private owned cleanup. Canonical and independent review precede acceptance.

Evidence under specs/evidence/rust-m0r8-retained-claim-recovery/. No production or test edits. Process loss, shutdown and recovery boundary are separate observations.
