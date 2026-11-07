# Public acceptance brief v2

Review a written migration plan only. No production-source inspection, code/test implementation, dependencies or executable acceptance tests are authorized for this deliverable. Future milestones receive settled public command/API briefs.

## Requirements

- R1: pin baseline `3c50f3a2c0`, Rust Core/Server/CLI scope, retained UIs/runtime and comprehensive public command/service inventory.
- R2: cover current HTTP/streaming/events/terminal/ACP contracts; earlier API compatibility is explicit additional work.
- R3: preserve first-admission-wins retries, pending controls, Steps/Attempts, interruption, instance plugins and restart recovery with possible repeated external effects.
- R4: include saved sessions, pending work, instruction state, events, plugin state, migration validation, exclusive ownership and rollback after writes.
- R5: address unchanged Promise/Effect/TUI/host plugins and SDK embedding. Old plugin imports remain mandatory restoration work until validated. Bridge feasibility is a gate; Workerd requires separate qualification.
- R6: give observable V2 sandbox/network/MCP/provider and Telegram/proxy/goal acceptance. Requested unavailable isolation rejects shell/local MCP without fallback; user approval cannot override sandbox policy.
- R7: ordered milestones include plugin spike, useful persisted/streamed Rust scenario and later UI/data/platform cutover gates.
- R8: distinguish baseline evidence, proposals, planned checks and actual results. Do not claim implemented parity or measured improvements.

## Examples

Retry user item A in Session S with changed text or delivery: original admission remains. A reused across Session or type conflicts. Pending cancellation and delivery-mode changes are separate operations with their own behavior.

First autonomous slice: start isolated server, create Session, accept prompt, stream deterministic response, read saved history after restart and apply an unchanged JS plugin. Negative cases include invalid input, conflicting ID, provider failure, interruption, compatibility-runtime failure and denied sandbox operation.

Restart scenarios include graceful shutdown/process death, durable attempt limits and uncertain external effects. The plan must not promise exactly-once recovery. Old plugins need compatibility fixtures independent of current V2 plugins; TUI rendering and SDK lifecycle remain distinct checks.

## Operation details

No tests required for this document review. Future baseline checks use Core's `bun run test` wrapper with isolated home/secret filtering, package-local `bun typecheck`, and canonical root `bun run check` for lint/typecheck. Bun tests do not run from repository root. `/goal` complete/blocked fixtures show specific behavior rather than proving unlimited autonomy.
