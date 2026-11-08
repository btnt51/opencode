# M3D shared logical-Step recovery

2026-11-08: isolated production candidate and independent test drafts under
construction. No M3D formatting, compilation, typechecks or behavioral tests have
run. No implementation acceptance is claimed.

Contracts: [implementation brief v1.4](rust-m3d-implementation-brief.md),
[public tester brief v1.4](rust-m3d-tester-brief.md),
[public interface schedule v1.2](rust-m3d-public-contract.md). Independent planning
review approved cancellation/error precedence, durable retry-decision admission
and invalid-delay fallback encoding. This is contract approval only.

Worktree `/tmp/opencode-rust-continuation`, branch `rust-continuation`, based on
`65fc91ef94`; source candidate checkpoint `e2d3b1e49b` explicitly records that
compilation, tests and final review are pending. Source edits are isolated from
the frozen M3C candidate. The original
worktree and its binary/tests/runtime/dependencies remain unchanged. Builds,
checks, runtime execution and dependency operations remain prohibited until root
confirms both frozen qualification jobs terminal. Integration/acceptance still
requires successful M3C qualification.

Rust owner has written exported `session_step`, actual native logical-runner
integration and persisted per-Session plugin-selection plumbing. Pre-hook durable
decision checkpoints have been corrected under the amended contract. Separate TS
owner has drafted SDK-backed scoped retry dispatch and transformed echo execution
using real V2 hooks. Both remain uncompiled/unreviewed production candidates.

Fresh-context public tester supplied a plan and initial dedicated Rust/Python test
drafts. Coverage is incomplete; approved public launch documentation and opaque
fixture references and [public retry-plugin authoring examples](rust-m3d-public-fixtures.md)
have been supplied. No production source/private reports were
sent to tester. All test results are pending, not passing by assumption.

Next gates: finish source and public test coverage, provision isolated dependencies
after the freeze, run new and retained checks, correct public failures through
owners and independently review the final diff. Preserve physical/legacy behavior,
shared Session coordination and old-profile recovery. Continuation/retry work does
not close Instructions, actual compaction, Responses/WebSocket adapters, controls,
jobs or broad plugin-domain parity, nor the full Rust migration.
