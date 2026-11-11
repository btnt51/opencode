# TESTER BRIEF v1.0.1 — M0.03.g

Plan first. Public CLI/HTTP/PTY only; no production source/process internals/DBs.

**ROOTG01:** latest matching selection. **ROOTG02:** empty-location Home. **ROOTG03:** preservation/evidence/cleanup.

## Runtime/inputs

One unittest/two ordered phases, same owned server/profile; client state fresh initially, no resetting tabs between phases. Owned Q/cwd,Q/other,Q/empty; configure BOTH launch cwds with supplied exact runtime files/B/packages/cli/node_modules alias. Actual HOME; owned application/state/config/temp roots; updates/model fetching disabled, no providers/dotenv/unrelated config.

ROOT_TUI_COMMAND_JSON=complete opaque CLI prefix array; append publicargs. ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON=complete argv for source status, no args/preload appended. ROOT_TUI_SOURCE_RUNTIME_JSON=existing supplied fixture object. ROOT_TUI_ARTIFACT_DIR=outputdir.

Before servers, runtime installed:

```
Bun --no-env-file ABS_ENTRY service status → stopped\n
PREFIX --version → opencode vlocal\n
```

Both exit 0/empty stderr. Genuine PREFIX serve --stdio --hostname 127.0.0.1 --port 0; keep stdin open; read {url}; synthetic Basic opencode:SECRET. Never publish credentials/Authorization values.

## Setup/expected order

POST /api/session (JSON), OMIT IDs/agent/model/prompt:

```
{"title":"ROOTG_ONE","location":{"directory":"ABS_Q_CWD"}}
{"title":"ROOTG_TWO","location":{"directory":"ABS_Q_CWD"}}
{"title":"ROOTG_OUTSIDE","location":{"directory":"ABS_Q_OTHER"}}
```

200/{data:SessionInfo}; returned opaque IDs/numeric time.updated. Expected cwd winner=max(time.updated,id), lexicographic descendingID tie-break. Confirm outside decoy is newer bysameordering; report failing precondition, no clock manipulation/guessed-spacing delays.

```
GET /api/session?directory=ABS_Q_CWD&parentID=null&order=desc&limit=20
GET /api/session?directory=ABS_Q_CWD&parentID=null&order=desc&limit=1
```

Encodevalues; {data:[...],cursor:{...}}. Require the independently expected first ID; exclude the outside session. Record before TUI. Top-level filter documented; no child-session runtime coverage claimed.

## Ordered phases

G01 PREFIX --server U --continue from Q/cwd. At 160×30 selected title in rightmost42cols, full Q/cwd and commands in composer footer in same frame; tabs alone are insufficient.
G02 same args from Q/empty; first confirm filtered list empty. Eventual Home Ask anything…/commands/full Q/empty. Do not clear cached tabs, type, supply session ID/prompt, fork/import orrequest a model.

G02 may have transient startup notification before Home. Preserve actual streams/notification; require exit 0/eventual Home. Do not reject just for permitted notification, suppress warnings orignore other failures.

Before/after phases verify GET /api/session/:id ({data:SessionInfo}) and list preserve IDs/title/location; GET /api/session/:id/message?limit=20=>{data:[],cursor:{...}}, /inbox=>{data:[]}, /api/session/active=>{data:{}}. Ordinary viewed timestamps may change. GET /api/info: 200, version local, positive integer PID, string array urls containing U; compare version/PID/URLs. No invented CLI request trace.

## Evidence/gate

Ctrl-X then q, client exit 0/no signal; natural server stdin EOF exit 0/no signal. Bounds: startup 90/quit 10/EOF 10 seconds; fallback is not acceptance. Retain setup/metadata/order/HTTP/frames, spawn/selection/quit/exit/failure milestones and private streams; explicit missing observations. Only write the dedicated test directory; preserve old helpers/defaults. Coordinator runs G01/G02 and affected F/A01 regressions only as needed, canonical Bun/AST/diff/cleanup audit/final review. Parent M0.03 open.
