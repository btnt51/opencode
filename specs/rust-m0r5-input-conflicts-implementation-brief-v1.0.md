# M0.44.r05 cross-session and cross-type input ID conflicts v1.0

Story 1-136. Accepted dependency M0.44.r04. Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, Bun1.4.2. Reuse exact unchanged Core test wrapper from M0.44.r07. No new fixture or production/test changes.

- **IC01** Source-derived identity rule permits repeat only if same Session and user/synthetic type. Core prompt conflict has tag Session.PromptConflictError, rejected sessionID and messageID. Core synthetic conflict has Session.SyntheticConflictError, rejected sessionID and inputID.
- **IC02** Owned handles test has two pending conflicts, other-Session prompt and same-Session synthetic on pending user ID. Original pending inputs retained.
- **IC03** Same test has two delivered conflicts after promotion and deliberate enqueue history removal, other-Session synthetic and same-Session prompt on delivered synthetic ID. Pending remains empty and original messages preserved.
- **IC04** Two prompt cases independently assert cross-session prompt ID rejection and prompt rejection when visible synthetic message owns the ID. The latter also confirms no new admission.
- **IC05** One exact Bun invocation from pinned Core, with only test/session-owned.test.ts and test/session-prompt.test.ts and three names from binding. Each case once, 3 pass, 0 fail, no timeout. Per-test30s/outer180s.
- **IC06** Verify pin, binary/fixture/source/config and wrapper digests, actual argv/cwd, opaque logs receipts, exit/reap and owned loopback root cleanup. Canonical check and independent review.

Coordinator owns documents, evidence and ledger. General identity rule is source-derived, passing assertions are observed, with scoped pending/delivered coverage. No full interaction matrix, restart, concurrency, raw event-count or parity claim.
