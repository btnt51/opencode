# 4-051 / M3.04.r03 — implementation brief v1.0

Shared admission/priority budget, attempt 14/14. Groups M3.04.r01 and M3.17.r01–02 are accepted. Product worktree `rust/target/continuation-worktree`.

- CPY-R01. A steered compaction that is the first steered control executes before waiting ordinary steers, regardless of its position among those steers. After successful compaction, deliver the steers once in admission order outside the compacted prefix.
- CPY-R02. The first steered move is a barrier. `[S1, move B, compaction, S2]` delivers S1 in source A, moves, then compacts and delivers S2 in B. `[compaction, S1, S2, move B]` completes compaction and both source steers before moving. Model wire and durable events agree on Location.
- CPY-R03. A settled control releases eligible durable work during the same drain. No extra explicit resume is required. Each terminal event and delivery occurs once. Pending state and destination follow the actual operation results.

Pinned source at `0cb1d0f04e` is Session `inbox.ts` selection/promotion and Session Runner. Reuse M0.44.r07 ordering cases and accepted admission 4-051 stage, move 4-060 and manual compaction 4-065. The older barrier fixture had unavailable compaction on empty history. New Rust cases deliberately supply real preceding conversation and observe success.

Selection and `initial_batch` already enforce the first-control barrier. `agent/execution.rs` currently returns immediately after manual compaction settlement. Investigate and repair the actual remaining drain while preserving process ownership, root continuation, interrupt/cleanup, and existing Location reselection. Initial production ownership is `rust/cli/src/agent/execution.rs`; discuss any truly needed wider path before writing while an independent overflow implementation is active. No automatic/overflow policy or changes to admitted control lifecycle. No tests or commits. Required checks are affected public scenarios, retained move/compaction regressions, Rust format/release check/strict Clippy/build/tests and independent review.
