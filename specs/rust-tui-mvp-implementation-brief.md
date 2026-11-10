# RUST-TUI-MVP — implementation brief v1.1

Analyst-approved contract. Shared [public annex v1](rust-tui-mvp-public-contract.md)
is normative. Authoritative checkout C:
`/home/btnt51/ai/opencode/rust/target/continuation-worktree`.

- **TUI-1 Connect:** production TUI connects to opt-in native
  `serve --tui-compat on --tool-policy none`: startup metadata/capabilities,
  Basic authentication and V2 SSE handshake. Explicit `--server` never discovers
  or replaces the installed service.
- **TUI-2 Create:** composer creates a durable native session with configured
  primary agent/model; reads/events agree on identity and placement.
- **TUI-3 Prompt/stream/interrupt:** Rust owns admission/execution/provider/history.
  Incremental answer appears before completion; terminal outcome settles idle.
  Interrupt excludes partial assistant content from committed history. Failures
  are sanitized.
- **TUI-4 Reopen/launch:** restart the same isolated DB, list/reopen stable committed
  content/identities, continue with history. One-command launcher plus offline demo.

Reuse native serve/agent dispatch/storage. Translate V2 records/events, not raw
M2A history. Add persistent projection metadata/enumeration only as needed;
preserve existing databases with additive changes, never resets. Retain production
CLI/TUI/client unchanged; no TypeScript SessionRunner or execution forwarding.

Read-only references: generated public client contracts, Solid connection/data,
TUI prompt path, `packages/tui/test/fixture/tui-client.ts`.

## Exclusive production write ownership

- `C/rust/cli/src/serve.rs`
- `C/rust/cli/src/agent.rs`
- `C/rust/cli/src/tui_api.rs` (optional new adapter)
- `C/rust/tools/tui-mvp.ts`
- `C/rust/README.md`

No tests, briefs, settings or other production edits. Other agents are working in
the same checkout: preserve their edits and adapt; do not revert unrelated work.
Never touch startup work or native-instructions/baseline-observations.json.

Use supplied absolute OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST,
OPENCODE_TUI_ENTRY and OPENCODE_TUI_CWD; optional OPENCODE_TUI_PRELOAD becomes
Bun --preload. Launcher starts Rust and existing CLI with explicit --server.
API Basic password is OPENCODE_RUST_HTTP_TOKEN; experimental Bearer unchanged.
Do not print secrets.

Single configured text-only agent/model, one execution at a time. Unsupported
inventories may be empty and are documented as unsupported, including filesystem
listing. Coding actions and nonempty attachments fail clearly. No full M0,
tools/plugins/media/compaction/full-parity work in this deliverable.

Implement four short increments in requirement order. Notify coordinator as soon
as bootstrap is runnable. Coordinator executes apps/builds/tests/Git: finite new
public e2e, actual retained TUI PTY, affected M2A/M2B regression, fmt, Clippy and
canonical Bun check. No full recovery/baseline corpus gate. Report changed paths,
observable progress and remaining issues concisely.

## Analyst addendum v1.2 — TUI-1 migration readiness

Authenticated GET /api/experimental/migration/v1 returns HTTP200 direct JSON
{"status":"completed"}, without data wrapper, for the accepted isolated native
database. This means legacy V1 migration is unnecessary in this storage domain,
not that legacy import/migration was executed. Read-only, no provider calls or DB
changes; underlying native isolation validation remains authoritative. Unsupported
methods/actions remain non-success. No generated client or protocol edits.

Acceptance: extend existing startup test, verify missing/wrong auth401, repeated
completed status and zero provider calls; rerun actual TUI unchanged. No extra
standalone test needed. All other v1.1 requirements/ownership/checks unchanged.

## Analyst addendum v1.3 — TUI-1/TUI-2 pending permission requests

Authenticated GET /api/session/:sessionID/permission returns HTTP200 wire
{"data":[]} for an existing native session: zero pending permission requests,
not policy rules and not permission approval. Unknown session404, missing/wrong
auth401. Read-only, repeated reads cause no providercalls. Unsupported permission
mutations remain non-success; do not add grants or no-op successes. Existing
serve.rs/tui_api.rs ownership sufficient. Public client permission.list({sessionID})
resolves to [] after unwrapping data. Extend existing session-read test for these
observables; no extra standalonecase. All other requirements including actual
TUI answer/stream and startup autosubmit remain unchanged.

## Analyst addendum v1.4 — TUI-3/TUI-4 automatic startup prompt

--prompt TEXT waits until configured primary agent and selected model are usable,
then automatically submits exactly once, without Enter or user actions. Delayed
startup agent/model responses must not lose prompt or duplicate session/admission/
provider execution. No polling, timed retries, or retries of failed admission/
provider operations. Preserve actual production TUI and manual input behavior.

Default real PTY/VT demo must show Rust TUI demo: PTY demo without injectedEnter.
Validate delayed public bootstrap responses deterministically; observe request/
output counts only, no frontend internals. Existing required checks unchanged;
include affected TUI package typecheck and affected review.

Additional exclusive production ownership: C/packages/tui/src/routes/home.tsx.
Existing local getters: agent.current(), model.ready, model.catalogReady,
model.selection(), model.available(selection). model.ready covers local prefs
only. Prevent premature submission reactively before consuming sent flag.
PromptRef.submit() is void; do not widen interfaces or assume return success.

## Analyst addendum v1.5 — TUI-4 real restart/reopen

After a real TUI prompt REOPEN_FIRST completes, restart same nativeDB/directory,
launch real TUI --session ID, verify chronological committed user/assistant pair,
then submit REOPEN_SECOND once and see its answer. Original message IDs/content
remain unchanged; public observations prove exactly one continuation admission/
execution. Use VT viewport and HTTP only, never storage queries.

GET /api/session/:id/message ordering: order=asc oldestfirst; order=desc newest
first; omittedorder defaults desc matching publicserver; invalidorder400. Follow
committed sequence, not lexicalIDs/timestamps. Same data/cursor wire envelope,
auth/unknownsession unchanged. Corpus uses limit20, no paginationexpansion.
Existing tests requiring chronology must explicitly request order=asc. Update
testplan before writing. Existing default/delayed --prompt tests unchanged.

Existing tui_api.rs ownership suffices. Clientrequests desc and reverses page; current adapterignoresorder. Launcheronly if demonstratedreopen defect, no TUI edits.
