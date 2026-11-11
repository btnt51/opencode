# TESTER BRIEF v1.0.2 — M0.03.i: root permission modes

Plan first. Read/write only owned C/rust/e2e/tests/cli-root-tui/**; do not investigate production. Add test_root_permission.py; reuse existing test helpers and coordinator-supplied accepted runtime operations.

ROOTI01–04: one unittest, four ordered real-TUI phases: no flag, --auto, --yolo, --dangerously-skip-permissions. One owned authenticated source server; distinct empty sessions; no prompts/model calls.

Coordinator supplies baseline CLI prefix P, approved Bun runtime fixture and owned Q. Dependency projection B/packages/cli/node_modules. Preserve actual HOME; isolate OPENCODE_TEST_HOME, XDG, OPENCODE_CONFIG_DIR, TMPDIR. Disable model fetching/updates; omit provider credentials/unrelated env. Copy approved CLI bunfig/tsconfig into cwd. Owned configuration cli.json: {"session":{"permissions":"prompt"}}.

Preflight without explicit preload: supplied source-entry service status exit0/stdout stopped+LF/empty stderr. P --version prints opencode vlocal+LF. Start P serve --stdio --hostname 127.0.0.1 --port 0; retain stdin, read JSON {url:U}. Synthetic Basic credential, username opencode.

GET /api/info:200, version:local, positive pid, urls containing U. Activate cwd through /api/integration?location%5Bdirectory%5D=ENCODED_CWD before sessions (accepted runtime operation).

POST /api/session:
{"title":"ROOTI_AUTO","location":{"directory":"ABS_CWD"},"permissions":[{"action":"rooti_ask","resource":"*","effect":"ask"},{"action":"rooti_deny","resource":"*","effect":"deny"}]}
200 {data:SessionInfo}; retain returned id; unique phase titles.

Subscribe authenticated GET /api/event before requests; await SSE JSON {type:"server.connected",data:{},...}. Relevant events: {type:"permission.replied",data:{sessionID,requestID,reply}}.

Launch P --server U --session ID [FLAG],160×30. Require selected title within rightmost42columns, owned cwd/footer commands in rendered frame.

POST /api/session/ID/permission:
{"action":"rooti_deny","resources":["ROOTI_DENIED"]} =>200 {data:{id:RID,effect:"deny"}}; pending remains empty.
{"action":"rooti_ask","resources":["ROOTI_ASK"]} =>200 {data:{id:RID,effect:"ask"}}.
GET same path =>{data:[PermissionRequest...]}; request has id,sessionID,action,resources.

Default: require matching pending and visible Permission required plus Call tool rooti_ask. Controller POST /api/session/ID/permission/RID/reply {"decision":"reject"} =>204; matching replied event reply:reject and pending empty.

Each flagged phase: no controller reply/confirmation keys; within10s matching reply:once event and pending empty. Preserve transient frames.

Each phase: messages ?order=asc&limit=20 =>{data:[],cursor:...}, inbox {data:[]}, active sessions {data:{}}, stable server identity. Quit Ctrl-X then q: exit0/no signal within10s. Startup90s. Server stdin EOF natural exit0 within10s; fallback never qualifies.

Retain raw streams, VT frames, HTTP/SSE/exits even failure; redact public credentials. All new phases required; affected F only if shared behavior changes. Coordinator runs approved tests, Bun, cleanup audit, final review.

## v1.0.1 — public active endpoint and transient UI

Active execution check is authenticated GET /api/session/active, HTTP200 JSON {"data":{}} throughout this no-execution scenario. /api/session/status is not the specified endpoint.

For flagged phases, no confirmation keys/controller reply restricts test inputs: controller neither approves through keyboard nor calls reply endpoint. Transient permission UI is allowed and retained, never rejected by a broad negative frame regex. Acceptance remains matching permission.replied reply:once and subsequent empty pending list.

All other v1.0.0 requirements and scope unchanged.

## v1.0.2 — existing acceptance clarified

Scope remains four phases. Only default must expose matching pending request. Flagged phases may approve before first pending read; require matching permission.replied reply:once and eventual empty pending list.

Within90s wait for complete selected-frame predicate: title in rightmost42columns plus owned cwd and footer commands in same frame. Partial render is not readiness.

Every phase/failure path retains outcome, elapsed time, available streams, frames and public observations. Every path attempts server stdin close and observes natural exit0 within10s; failure explicit, fallback never normal success. SSE observer shutdown bounded; its failure/timeout recorded and must not prevent server cleanup. No extra scenarios/regression runs.
