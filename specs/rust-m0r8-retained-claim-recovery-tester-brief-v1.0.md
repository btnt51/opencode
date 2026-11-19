# Public acceptance brief v1.0 — 1-150 / M0.45.r08

- **RP01**. Recheck actual archived G03 Session-owner SIGKILL with exit137 before provider response, same-state automatic recovery and terminal reopen without new work.
- **RP02**. Accepted shutdown case observes a retained claim when local ownership ends. Accepted completion control observes claim cleared.
- **RP03 — RP-COUNT**. Recovery records count1 with a live claim. Scope shutdown preserves both.
- **RP04 — RP-LIMIT**. Explicit maximum2 and stored count2 cause next recovery to terminalize without a drain, record aborted failure and clear the claim and counter to zero. Default10 comes from pinned source.
- **RP05 — RP-ONCE and RP-ACTIVE**. Two eligible Sessions each resume once and receive one restart notice. Completion clears and repeat sweep adds nothing. A Session already draining is left in place with count0 and no restart notice.
- **RP06**. Four exact selected Original cases pass, zero fail. Verify unchanged identities, 30s per test, outer180s, natural exit/reap and private owned cleanup, plus canonical and independent review. Distinguish observed process loss, controlled test limit and source-derived default.

The archive does not observe ten actual process deaths or exactly-once external effects.
