# 4-068 / M3.17.r03 — implementation brief v1.0

Attempt 1/14. M3.17.r01 and M3.17.r02 are accepted. Use the same production owner and worktree as 4-051. Track this budget separately.

- OR-D01. Eligible steers keep admission order up to the next control at a safe boundary. Queued work waits during model execution.
- OR-D02. Steers have priority when idle. With none ready, deliver exactly one queued item and reevaluate before the next queued item. New steers admitted during its actual request run before the next queued item.
- OR-D03. A queued compaction remains behind steered work and before later queued work. Successful or failed compaction releases later eligible work. Cancelling pending compaction leaves ordinary work eligible without beginning provider compaction.
- OR-D04. Acknowledged delivery changes and cancellation control eligibility at the next boundary. Delivery and terminal events occur once and persist through same-profile reopen.

Pinned authority is OpenCode 2.3.2 at `0cb1d0f04e`, `session/inbox.ts` functions `promote`, `pendingSteers`, `beforeControl` and `firstQueued`, plus Session Runner. Existing M0.44.r07 queue/steer/idle/compaction cases establish ordering. Reuse accepted native admission and real control effect observations. The same 4-051 code path may resolve the return-after-compaction issue. Keep one public result per requirement for this separate story. Initial production scope `rust/cli/src/agent/execution.rs`. Preserve manual lifecycle and overflow behavior. No tests or commits. Run actual focused ordering tests and retained controls, then Rust format, check, Clippy, build, tests and independent review.
