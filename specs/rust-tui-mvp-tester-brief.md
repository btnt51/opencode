# RUST-TUI-MVP — public tester brief v1.1

The shared [public annex v1](rust-tui-mvp-public-contract.md) is normative.
Return a test plan before writing. Use public HTTP/exported client APIs and
subprocess/PTY behavior only. Do not read/search production source, inspect
implementation state, use private helpers or query databases. Ask coordinator
for missing contract details; generated source is not test input.

- **TUI-1 Connect:** Basic credentials permit startup reads, SSE and usable
  production TUI composer; missing/wrong credentials fail. One configured primary
  agent/model is visible.
- **TUI-2 Create:** create via composer/public API; list/get agree on ID/directory.
  Startup/list/read must not call provider.
- **TUI-3 Prompt/stream/interrupt:** controlled loopback provider streams Hello,
  then ` world` for hello. First text arrives before completion; committed answer
  is `Hello world`, status idle. Interrupt produces terminal interruption/idle
  without committed partial assistant. Provider failure is sanitized, not success.
- **TUI-4 Reopen/launch:** same DB/directory after restart lists/reopens identical
  committed identities/content; next prompt includes previous conversation.
  Actual production TUI demo returns `Rust TUI demo: <user text>`.

Plan 5–8 meaningful cases: auth/bootstrap, create/stream/history,
restart/continuation, interruption, unsupported-input/provider-error, launcher
help/demo with real PTY. No paid calls. Temporary DBs and synthetic secrets only.

Coordinator supplies absolute OPENCODE_BUN, OPENCODE_RUST_BIN,
OPENCODE_BRIDGE_HOST, OPENCODE_TUI_ENTRY, OPENCODE_TUI_CWD, optional
OPENCODE_TUI_PRELOAD. Actual TUI argument array, cwd OPENCODE_TUI_CWD:

```text
[OPENCODE_BUN, "--no-env-file", optional "--preload", OPENCODE_TUI_PRELOAD,
 OPENCODE_TUI_ENTRY, "--server", SERVER_URL,
 "--session", SESSION_ID, "--prompt", TEXT]
```

Omit both preload entries if unset. Omit session for creation; omit prompt for
typed input. Set OPENCODE_PASSWORD to temporary server token. Never inspect
entry/preload files. An honest experimental version warning is acceptable.

Launcher public command:

```text
bun --no-env-file rust/tools/tui-mvp.ts --demo --db ABS_FILE --directory ABS_DIR
  [--session ID] [--prompt TEXT]
```

Live omits demo and requires --model NAME and OPENROUTER_API_KEY; optional
--base-url defaults to https://openrouter.ai/api/v1. Help exits 0 without launching;
invalid arguments exit 2; runtime/credential failure is nonzero with concise
stderr. No secrets printed. Unsupported inventory may be empty; coding actions
must fail clearly.

Exclusive write paths under C=/home/btnt51/ai/opencode/rust/target/continuation-worktree:
`rust/e2e/test_tui_mvp.py`, `rust/e2e/fixtures/tui-mvp/**`.
Other agents work in the checkout; preserve their files. Standard-library Python
HTTP/subprocess/PTY and configured Bun/public client imports are available.
Coordinator runs checks; do not execute applications/tests/Git yourself.

Run from C/rust: `PYTHONPATH=e2e python3 -B -m unittest -v test_tui_mvp`.
Keep failures to public inputs/results, without private tracebacks or secret bodies.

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
