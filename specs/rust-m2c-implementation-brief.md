# Implementation brief RUST-M2C v1.2

Apply [v1.2 operational clarification](rust-m2c-public-addendum.md). No new production test hooks; cleanup-unconfirmed may be statically reviewed if public fixture injection is unavailable, without changing mandatory behavior.

Implement M2C-01..07 in [public contract](rust-m2c-public-contract.md). Preserve SDK baseline selection and all M2A/M2B defaults.

Ownership: rust/cli/src/agent.rs, necessary serve.rs forwarding, rust/tools/m2c-*.ts only. No tests/docs/workflows or unrelated code; preserve others' edits. No new dependency needed. Coordinator owns docs/CI and runtime execution.

Add optional max-steps1..4/default4 and paired OpenRouter USD/million cap flags. Native request payload gets exact bounded provider routing object only when enabled. Maintain no retries/redirects/proxy discovery and256-token bound. Serve already forwards native flags; use existing validation ownership. Do not delegate inference to TS AI SDK.

Harness CLI plan/run reuses existing selectCandidate unchanged, fresh catalog with no Authorization. Use compiled serve HTTP/SSE/fixed JS echo, temporary data and separate check limits1/2/1, one admission/check, no retry/resume, at most4 physical calls. Validate durable public evidence for text, actual JS echo+continuation, cancellation. Never qualify fixture run as live. Native model parser stays strict.

Enforce global180s including catalog/setup/cleanup, reserve10s cleanup, check45s/remaining budget. Cleanup confirmed before next check; fail/blocked stops profile. Account requests using final public history; nullable per-check/total counts when final accounting unavailable, never guess. Error reasons finite/sanitized. Key only child env/provider Bearer, never argv/raw output/logs/catalog; harness does not discover/read dotenv. Operator Bun env-file loading is separate. No user DB/config writes.

Required: Rust fmt/check/Clippy/test/release locked/offline, harness strict typecheck, new deterministic public suite, retained M1/M2A/M2B, root bun check and final review. Implementer runs build/static checks and reports GO; coordinator runs e2e/regressions and credentialed smoke after review. Full M0/V2/full M2 remain open.
