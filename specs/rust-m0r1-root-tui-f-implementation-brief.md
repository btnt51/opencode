# IMPLEMENTATION BRIEF v1.0.0 — M0.03.f

**ROOTF01:** genuine public API creates two empty titled sessions, no model execution.
**ROOTF02:** --session opens explicit session/recorded directory in real TUI.
**ROOTF03:** session IDs/titles/empty history and server identity preserved.
**ROOTF04:** evidence and normal cleanup.

## Finite ordered catalog

Same owned profile/server. Create TARGET title ROOTF_TARGET at Q/project, then OTHER title ROOTF_OTHER at Q/cwd.

| Phase | Arguments from Q/cwd | Required frame |
| --- | --- | --- |
| F01 | --server U --session TARGET_ID | ROOTF_TARGET in right sidebar; Q/project composer footer; commands |
| F02 | --server U --session OTHER_ID | ROOTF_OTHER in right sidebar; Q/cwd composer footer; commands |

Normal quit between phases. No continue/prompt/fork/restart.

## Verified technical context/public setup

Pinned POST /api/session accepts optional title/location without agent/model. Creation persists only session, no prompt admission/execution. --session routes directly to supplied session; recorded location becomes view location. At160×30 the auto right sidebar is42columns and displays supplied title. Existing-session composer lacks Home placeholder; do not require Ask anything….

POST /api/session, Content-Type application/json, Basic opencode:SECRET:

```
{"title":"ROOTF_TARGET","location":{"directory":"ABS_Q_PROJECT"}}
```

Repeat OTHER/ABS_Q_CWD; require200/{data:SessionInfo}, server-returned opaque IDs.

Public GETs:

```
/api/session/:id                 => {data:SessionInfo}
/api/session?limit=20            => {data:[SessionInfo...],cursor:{...}}
/api/session/:id/message?limit=20 => {data:[],cursor:{...}}
/api/session/:id/inbox           => {data:[]}
/api/session/active              => {data:{}}
/api/info                        => local, stable PID/URLs
```

List contains both IDs, no order assumption. Before/after each phase verify titles/locations, empty messages/inbox, no active execution and server identity; ordinary viewed timestamps may change.

## Runtime/ownership/gate

Reuse accepted source-dev fixtures and genuine serve --stdio --hostname127.0.0.1 --port0 (separate flags/values), synthetic password/open stdin, {url} readiness. Runtime installed before source preflights: Bun --no-env-file ENTRY service status => stopped+LF; SOURCE_PREFIX --version => opencode vlocal+LF, exit0/empty stderr; first lacks explicit preload.

Exact pinned bunfig/tsconfig/B/packages/cli/node_modules, actual HOME/owned roots, clean env, updates/model fetch disabled. No dotenv/unrelated config/provider credentials.

No production edits. Tester only C/rust/e2e/tests/cli-root-tui/**. Coordinator runtime/evidence/cleanup. Preserve old helpers' default frame/lifecycle semantics. Required new gate F01/F02; A01 if shared helper/accounting affects it; expand only affected checks, reuse unchanged accepted evidence. AST/diff, canonical Bun check, cleanup audit/final review required.

Client160×30 VT: selected title in rightmost42cols, full short selected directory and commands in composer footer, not elsewhere/tabs. Ctrl-X then q, clients/server exit0/no signal. Startup90s, quit10s, stdin-EOF server shutdown10s. Fallback never acceptance; retain partial setup/failures. Parent M0.03 open.
