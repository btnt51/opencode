# M3D experimental shared-Step recovery — acceptance

Accepted2026-11-09 for declared M3D01–08 and retained COMPAT requirements,
including referenced runtime/cancellation/cross-accounting clarifications. This
closes the implemented experimental deliverable, not the full M3 macro stage.

Current optimized candidate SHA256:
c9766f05bbf4eeee704d9d589af70e44e4662f6a97b06875de99b40a517e99a6,
rust/target/native-instructions/candidates/native-instructions-v14-release-r1/opencode-rust.
All14 production and10 retained-test hashes match the frozen release/current
checkout. Package and bridge-host tracked sources match c6b34291ab.

Final runtime evidence:222/222 retained tests in5179.615s;129/129 bridge/bootstrap
in985.562s;9/9 cancellation in79.396s. The retained TUI/Node suite passed8/8
in28.63s with actual Node24.21.0 and the specified60000ms timeout. A prior consumer
invocation omitted Node's NVM PATH and used an invalid5000ms default; that failed
run remains failed historical evidence. These TUI/Node checks establish retained
frontend/helper behavior, not native Rust V2 API equivalence.

Fresh source-bound fmt, locked/offline all-target Clippy with warnings denied and
all36 Rust tests passed. Canonical Bun check passed35/35 tasks. Frozen binary
hashes before/after runtime checks match. Raw logs/markers and file hashes are
bound by rust/target/qualification/m3d-current-qualification-r7.json.

Final read-only review found no blocking gates or confirmed defects. Native
execution uses the shared run_step; durable admission/settlement, separate
allowances, cancellation/commit precedence and required malformed/valid tool
completion scenarios match the public briefs. Exact literal-success TOOL_FAILED
lacks a standalone regression; reviewer confirmed it is not an explicit required
scenario and classification is independent of output content. This remains a
nonblocking coverage limitation.

Historical4ff failed qualification runs and older partial proofs are not promoted.
The current c976 disposition is independently supported by the current frozen
inputs and complete checks. Runtime used isolated local state and loopback fixtures.

Full M0/M2/M3, NI07, actual compaction, broader protocols/controls/jobs/plugins,
existing V2 API consumers, user-data migration and release/default switching are
still open. Shared role workspaces do not provide strict OS source isolation.
