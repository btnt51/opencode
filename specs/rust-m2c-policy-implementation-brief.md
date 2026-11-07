# Implementation brief RUST-M2C v1.5 — phase tool policy

Implement M2C-10 [public amendment](rust-m2c-policy-public-contract.md); prior requirements remain except explicit overrides. Actual diagnostic proved a successful automatic tool consumed the stream phase's one-step allowance. Native default behavior was correct; full qualification must control phase tool choices.

Ownership: rust/cli/src/agent.rs, necessary serve.rs forwarding, rust/tools/m2c-*.ts only. No tests/docs/dependencies/TS protocol/generated clients or unrelated code. Preserve others' edits.

Add native optional tool-policy auto(default), none, echo-once. Apply exact request mapping and enforcement from public amendment. Reject policy-violating model spans before JS dispatch/assistant persistence. Retain existing invalid argument TOOL_FAILED classification. Full harness selects none/echo-once/none; diagnostic retains auto. Preserve maxstep1/2/1, provider caps,256 tokens, no retries/fallbacks and cleanup/accounting/report fields.

Validate direct native request choices/default/violations, full-profile exact four choices, genuine JS result+continuation and diagnostic behavior. Run fmt/check/Clippy/test/release locked/offline and strict harness typecheck; report GO. Coordinator runs full updated M2C, affected M2A33/M2B23, root check and final review. Prior129 bridge/bootstrap evidence retained if paths unchanged, explicitly disclosed. No real calls by implementer. Coordinator alone may run one fresh full<=4 after passing checks/review; three prior requests plus at most four fresh requests means cumulative total<=7. Full M0/full M2 remain open.
