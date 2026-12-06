# 4-065 / M3.17.r02 — implementation brief v1.0

Attempt 1/14. M3.15 is accepted. Product worktree `rust/target/continuation-worktree`.

- CC-R01. One pending manual compaction per Session. Same-ID retries and concurrent new IDs return the existing receipt with its original ID, created time and delivery. Cross-Session and cross-type occupied IDs conflict. Unknown Session returns not-found.
- CC-R02. Pending delivery can be updated. Pending cancellation consumes the control without starting compaction or projecting a compaction message. HTTP DELETE is idempotent on unavailable IDs. Cancelled compaction ID may be freshly admitted because cancellation created no projected compaction message. An already-delivered ID conflicts, including after failure.
- CC-R03. Delivery consumes the pending item, publishes one started operation and one terminal result. History shows actual completed or failed status. Failure includes the manual input ID and preserves the earlier checkpoint and transcript. Advisory wake and reopen do not repeat settled controls.
- CC-R04. Deleting a delivered item does not affect its active compaction. Interrupting the Session fences the held request and records one failure of type `aborted` with a message. The prior checkpoint survives and no pending or active compaction remains. A fresh later control can succeed.
- CC-R05. Reopen preserves pending cancellation, re-admission and terminal outcomes. Other Sessions remain independent.

Pinned source at `0cb1d0f04e` is `packages/core/src/session/{inbox,session}.ts`, `runner/llm.ts` and `packages/server/src/handlers/session.ts`. Relevant tests include `session-compact.test.ts`, `session-owned.test.ts` and runner manual compaction. Existing Original observations M0.48.r02, M3.04.control-admission and M3.15 cover pending/coalescing and provider completion and interruption. Reuse those observations without launching a new Original profile.

Current Rust admission rejects cancelled IDs permanently, and public history projects only completed compactions. Verify and repair scoped lifecycle gaps. Existing HTTP idempotent DELETE and accepted route and accounting behavior remain in scope for regression. Use `rust/cli/src/{session_control,session_storage,tui_api,agent}.rs` and directly required `agent/{execution,projection,event_log}.rs`. Inter-control priority, automatic compaction and instruction epoch are separate stories. Do not edit tests or commit. Run format and focused validation with the existing shared release target.
