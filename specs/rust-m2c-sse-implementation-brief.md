# Implementation brief RUST-M2C v1.3 — SSE accounting

Implement M2C-08 in [public amendment](rust-m2c-sse-public-contract.md); previous M2C requirements remain. Only production write path: rust/cli/src/agent.rs. Do not edit harness, tests, SDK policy, schemas, CLI flags, dependencies or budgets. Preserve others' edits.

Technical context: first native credentialed run stopped with PROVIDER_PROTOCOL after one request; evidence remains failed. Native provider rejects any choice after accepting finish. OpenRouter explicitly documents a subsequent choice0 accounting chunk with content-free delta, same finish and usage before DONE. No diagnostic paid request is needed.

Accept only the amendment's narrow accounting frame at most once. Keep strict errors on output after finish, changed finish, missing/empty/nonobject usage, malformed/error data, repeated accounting and post-DONE data. Preserve empty-choice usage handling, EOF/body deadlines/bounds and history/tool-pair atomicity. No extra emitted model events or messages from accounting metadata. No interpretation of usage counters or native finish metadata beyond stated types.

Run fmt/check/Clippy/test/release locked/offline. Coordinator runs new deterministic M2C fixtures, affected M2A33+M2B23, root canonical check and final review. Existing129 bridge/bootstrap evidence may be retained because parser-only change leaves those paths unchanged; rerun if diff/failures implicate them. Report actual checks. After passing validation/review coordinator alone may run one fresh capped four-request qualification; no live requests by implementer. Full M0/full M2 remain open.
