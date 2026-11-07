# Implementation planning brief v2

Deliverable: correct `specs/rust-migration.md` against pinned baseline `origin/v2-port-base@3c50f3a2c0`. Planning/documentation only; no production implementation, tests, dependency installation or data migration. Coordinator owns the plan and brief documents.

## Requirements

- R1 Scope: full functional Rust Core/Server/CLI migration; retain JS TUI/web/Electron and required compatibility runtime. Inventory baseline CLI, protocol, SDK consumers and Core imports.
- R2 Transport: actual baseline endpoints, operation IDs, schemas/errors/auth, SSE/replay, WebSocket/PTY and ACP. Earlier APIs form an explicit additional compatibility lane; remove assumptions about the old combined server.
- R3 Sessions: preserve admission/delivery atomicity, first-admission-wins user/synthetic retries, operation-specific controls, editable/cancellable pending delivery, steer/queue priorities, logical Steps/Physical Attempts, retry accounting, interruption/settlement, instance selection and durable claims with at-least-once restart recovery. Do not promise exactly-once.
- R4 Data: actual tables/journals, instructions state/entries/blobs, jobs, plugin storage and import paths. Backups, validation, one writer/recovery owner, copied-data rehearsal and rollback after new writes; no blind historical replay.
- R5 Plugins/SDK: complete baseline public plugin API, source loading and lifecycle; preserve nonserializable callbacks/AI SDK objects through a verified boundary. Old public plugin compatibility remains mandatory via additional adapter/restoration work, not baseline support. Treat in-process SDK and Workerd separately.
- R6 Fork/security: V2 Core sandbox, restricted networking/provider/MCP policies, environment filtering, Telegram/proxy and `/goal`; requested unavailable sandbox fails closed, permission approval does not waive it. Preserve documented boundaries without claiming universal plugin/backend isolation.
- R7 Execution: baseline inventory and bridge spike, isolated Rust CLI/server/session/provider/plugin slice, then full parity, UI/runtime adapters, migration and packaging. Dependencies, exit gates and parity matrix required.
- R8 Evidence: distinguish verified baseline, proposals and future checks; record actual tooling and baseline commit; no implementation/test success or performance claims without evidence.

## Technical evidence

Current packages are `ai`, `core`, `protocol`, `server`, `client`, `sdk`, `plugin`, `cli`, `tui`, `simulation` and related UI/util packages. Removed `opencode`, `llm`, `sdk-next` and old CONTEXT must not be presented as current paths. Root dev starts CLI. Sandbox/notification live in Core.

SessionInbox stores pending user/synthetic/compaction/move items; delivery atomically consumes the row and inserts the message. Same Session/type user/synthetic retry ignores changed payload/metadata/delivery. Durable claims enable managed startup recovery with persistent attempts; default 10, at-least-once. Instructions replaces System Context registry. Session movement retains instruction epoch; compaction moves it; committed revert clears it.

Plugin imports: `@opencode/plugin`, `/effect`, `/host`, `/tui`. Context includes session/tool/storage/RPC/MCP/provider/model/shell and more. Transform editors are synchronous. Previous `@opencode-ai/plugin` APIs are absent and require separately scoped adapters. SDK supports Promise/Effect, Workerd and Session-selected instance plugins. TUI still imports Core.

Key paths: Core `session/{inbox,execution,execution/restart,sql,instructions,instruction-*}.ts`, `instructions/`, `sandbox.ts`, `sandbox/network.ts`, `notification.ts`; Plugin `src/{promise,effect,tui}`, host/source loaders; SDK README and entrypoints. V2_HTTP_API_AUDIT is an inventory aid, not authoritative operation count. Security-audit descendant adds documentation only.

Allowed writes: the requested migration plan and coordinator-managed briefs only. Reviewer checks evidence-consistent references, R1–R8 and clear separation of existing support from proposed work. No production/test edits or actual implementation validation expected for this task.
