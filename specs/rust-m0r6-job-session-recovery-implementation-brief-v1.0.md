# Implementation brief v1.0 — 1-154 / M0.48.r06

- **JR01**. Use accepted M0G G03 archived actual Session-owner SIGKILL following provider request and before response, exit137, same database reopen automatically resumes the original input, one admission/delivery/User and one restart notice, terminal reopen no new primary/notice. Verify operations10–18,40–41,63–66 and qualified cleanup report SHA ad7128f05a32186cca1ae11b0f94c04663fee6fea9452246d511724450797302.
- **JR02**. Exact pinned Job test “recovers a background marker after its process-local registry closes” verifies new registry reads the same durable running job ID and acknowledges it.
- **JR03**. Exact “keeps shell owners idle until a user prompt delivers recovered notices exactly once” verifies recovery marks one pending notice for each owner without immediately running idle Sessions. Repeated sweep leaves notices unique. User steering later consumes one cancellation/restart notice per owner.
- **JR04**. “does not duplicate a shell notification already admitted” and “does not duplicate a shell notification already delivered” each preserve the single original synthetic item and acknowledge its marker.
- **JR05**. “resumes a background subagent and notifies its parent exactly once” verifies one child drain, parent resume/completion wake and unique completion metadata after repeated sweeps.
- **JR06**. Use exact combined selector for those five tests in pinned Core test/job.test.ts and test/session-execution.test.ts, Bun1.4.2, timeout30s each, outer180s, private owned scopes, natural exit/reap. Require5/5, hashes, canonical and independent review. Write specs/evidence/rust-m0r6-job-session-recovery/ and qualification.

The accepted process-loss lane concerns Session execution. The Job recovery lane uses unchanged Core application/service tests with controlled work and persisted markers.
