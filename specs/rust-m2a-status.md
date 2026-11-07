# M2A execution status

2026-11-07: implementation started on rust-foundation, using the accepted M1 bridge-readiness foundation. Contract v1.2 (with the linked addendum): [public behavior](rust-m2a-public-contract.md), [implementation brief](rust-m2a-implementation-brief.md), [independent tester brief](rust-m2a-tester-brief.md).

Deliverable: experimental Rust JSONL agent with isolated SQLite, native provider HTTP/SSE and fixed legacy JS echo execution. Source and release binary are implemented. Format, Cargo check, Clippy, release build, host typecheck and root Bun check (35/35) passed. Cargo test passed with zero built-in unit tests; behavior is tested through public e2e.

The first completed public run executed 29 cases in 225.674s with six failures. Review identified storage error handling defects, test fixture errors and ambiguous limit/startup behavior. Analyst-approved [v1.2 clarification](rust-m2a-public-addendum.md) resolves those ambiguities. After production corrections, 31 of 33 public cases passed in 353.948s; the remaining two failures were confirmed test assertions about shutdown event ordering and EOF readiness. Those assertions are corrected and affected static review passes. Final runtime validation passed: all 33 public tests in 387.851s and all 129 retained bridge/bootstrap tests in 1198.507s. M2A is accepted as an experimental slice, not full M2. Earlier interrupted harness runs are not qualification evidence.

Full M2 acceptance still requires the full M0 behavioral/performance baseline, HTTP adapter and a separate live smoke. Existing V2 storage, arbitrary plugins, permissions, parallel Session execution and production cutover are not qualified by this slice.

Final evidence: `logs/m2a-e2e-final.log`, `logs/m2a-retained.log`, `logs/m2a-report.json`. Two repeated shutdown cases passed in 56.646s and are a subset of the 33. Release SHA256: `3ee4a61303d205272cd6aee1026267e64ae6a0820050f864b6b322af793bb23e`.

Final affected static review passed. Workflow YAML parsed; remote CI was not run. The successful log contains a nonfatal subprocess ResourceWarning. Storage-error paths were reviewed statically without disk fault injection; interruption during JS execution and after emitted text has limited direct coverage. No external provider calls were made. One execution/process and fixed echo only remain explicit scope limits.
