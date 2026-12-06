# 4-064 / M3.14.r01 — implementation brief v1.1

Attempt 1/14. Groups M3.12 and M3.15 are accepted. Product worktree `rust/target/continuation-worktree`.

- IE-R01. A successfully stored `session.compaction.ended` advances that Session’s instruction epoch in the same transaction. Promote the already observed current values to baseline and retire the chronological updates covered by the checkpoint. Promotion does not read instruction sources again.
- IE-R02. Compaction preparation sees baseline A and the chronological change to B. The first request after successful compaction begins with baseline B and omits the covered B update. Later C remains chronological until another success. For explicit Responses, preserve the separation between initial system material and historical updates through `prepared_compaction::conversation`, which currently hoists all system messages. Preserve existing legacy request behavior.
- IE-R03. Provider error, invalid output, interruption and unavailable compaction leave existing baseline and later updates intact. Keep the 4-059 accounting and native checkpoint behavior.
- IE-R04. Persist promotion through reopen. Support profiles with missing instruction state. Startup does not implicitly advance existing profiles.
- IE-R05. Keep historical instruction messages and existing move, revert and fork contracts. Reverting a conversation-only suffix after successful compaction preserves the promoted baseline.

Pinned source at `0cb1d0f04e` is `packages/core/src/session/{projector,instruction-state,history}.ts` and `runner/to-llm-message.ts`. `InstructionState.advanceEpoch` copies current values into initial values after completion in the same transaction. Its promotion body agrees with the accepted A→B and unsuccessful C observations in `specs/evidence/rust-m0r7-instruction-epoch/projection.json`. The older revert observation is superseded. No new Original run is needed for these matching observations.

Rust durable event sequence differs from the one-based raw history ordinal used by filtering and revert. At checkpoint raw length N, N+1 is the first future raw row while N is the inclusive processed boundary. Do not treat the first future message as part of the checkpoint’s rewind watermark. Reuse the current instruction state and local transaction. Use `instructions.rs`, `session_control.rs`, `session_storage.rs`, `agent/{execution,prepared_compaction,logical,session_transitions}.rs`, or the explicit-route message normalization call site in `agent.rs` where strictly needed. Keep this change out of automatic and control policy. No tests or commit. Run format and focused validation without rebuilding duplicate targets.

IE-R01/02 acceptance uses logical JSON structure. A top-level `instructions` field remains initial guidance regardless of serialized property order. IE-R05 verifies revert over the supported JSONL `agent` operation between two HTTP owners of the same isolated profile. No adapter surface change is required.
