# M0.44.r06 cancel and change pending delivery v1.0

Story 1-134. M0.44.r01 accepted. Baseline 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Existing focused tests ground both mode directions, cancel/re-admit and public conflict tags. The new observation captures complete durable state, ordered events and a projected message before and after all relevant operations.

- **CU01** Use a single owned real Original Core app and SQLite. Reuse the established first-admission probe real route/handle/DB wiring without adding HTTP. Format and mode contract from pinned Session and Inbox modules.
- **CU02** Two separate sessions and a passive execution scheduler. Init user and synthetic on primary, and one sentinel user on other. Exact public cases and receipt schema supplied with brief. No initial wakes.
- **CU03** Use real handles' steerInbox/queueInbox/cancelInbox/prompt. Read independent committed snapshots of both before/after each operation. Changes affect exactly one typed event and one pending item while maintaining order, ID, payload and time. No state mutation when changing to current mode.
- **CU04** Repeat same mode, foreign cancel, repeat cancel and mutation after delivery report exact public Core InboxConflictError. Snapshot both unchanged. HTTP error handling can differ; this observes direct Core.
- **CU05** Re-admit cancelled user's same ID with updated input. Promote oldest queue through actual Inbox, leaving user pending and making only original synthetic visible. Final events seq0–7; one advisory wake, no execution resumes or model calls.
- **CU06** Scope markers and one output JSON after real disposal; natural exit0 in owned workspace with 40s/10s/65s operation/disposal/outer caps. Hash pinned runtime, sources, fixture and verifier. Canonical check and independent final review. No production edits or parent/epic acceptance.

Coordinator owns binding, documentation, ledger and qualification. Evidence worker owns only `specs/evidence/rust-m0r6-pending-mutation/run-probe.ts`. Public verification belongs to separate tester.
