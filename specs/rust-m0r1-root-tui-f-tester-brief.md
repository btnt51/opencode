# TESTER BRIEF v1.0.0 — M0.03.f

Plan first. Public CLI/HTTP/PTY only; no production source/process internals/DB inspection.

**ROOTF01:** public empty-session setup; **ROOTF02:** explicit selection/location; **ROOTF03:** preservation; **ROOTF04:** evidence/cleanup.

## Runtime

Supplied source command/accepted runtime files, B/packages/cli/node_modules alias, clean environment. Actual HOME; owned test-home/XDG/config/temp/cwd; updates/model fetching disabled. No provider credentials/dotenv/unrelated configuration.

Install runtime before preflight, before servers:

```
Bun --no-env-file ABS_ENTRY service status → stopped\n
SOURCE_PREFIX --version → opencode vlocal\n
```

Exit0/empty stderr. Start genuine SOURCE_PREFIX serve --stdio --hostname 127.0.0.1 --port 0; keep stdin open, parse readiness {url}. Synthetic Basic opencode:SECRET, no Authorization/token values in public evidence.

## Public setup

POST /api/session, JSON Content-Type:

```
{"title":"ROOTF_TARGET","location":{"directory":"ABS_Q_PROJECT"}}
```

Create OTHER with ROOTF_OTHER/ABS_Q_CWD. Omit agent/model/prompts. Require200/{data:{id,title,location,...}}, retain opaque returned IDs.

Verify:

```
GET /api/session/:id                 → {data:SessionInfo}
GET /api/session?limit=20            → {data:[SessionInfo...],cursor:{...}}
GET /api/session/:id/message?limit=20 → {data:[],cursor:{...}}
GET /api/session/:id/inbox           → {data:[]}
GET /api/session/active              → {data:{}}
GET /api/info                        → local, stable PID/URLs
```

List must contain both IDs, no order assumption. Before/after each phase preserve IDs/titles/locations/empty messages/inbox/no active execution and server identity. Ordinary viewed timestamps may change.

## Two ordered phases

Same owned profile/server, cwd Q/cwd. F01 PREFIX --server U --session TARGET_ID; normal quit; F02 same with OTHER_ID. No continue/prompt/fork/restart or typing/model requests.

Use160×30 PTY. One decoded VT frame must contain exact selected title in **rightmost42columns**, full short selected directory in composer footer, and commands in composer footer. F01 ROOTF_TARGET/Q/project; F02 ROOTF_OTHER/Q/cwd. Title in tabs elsewhere does not prove selection. Do not require Home's Ask anything… placeholder.

Quit Ctrl-X then q; require exit0/no signal. Capture selected frames, argv/sanitized env, streams, milestone timestamps, public HTTP outcomes/IDs/failures; explicitly mark missing observations. Preserve partial setup evidence. Full streams stay private when they contain internal diagnostics; public summaries/frames must redact synthetic credentials.

Close server stdin: naturalexit0/no signal within10s. Client startup90s/quit10s. Fallback cleans leaks but never establishes acceptance. Coordinator verifies cleanup.

Only write C/rust/e2e/tests/cli-root-tui/**; preserve prior cases/default helper behavior. Required new gate both F phases; A01 if shared helper/accounting affects it, expand other affected cases only. Coordinator runs required checks, canonical Bun/AST/diff/audit/final review. Parent M0.03 remains open.
