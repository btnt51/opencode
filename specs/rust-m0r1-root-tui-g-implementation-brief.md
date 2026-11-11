# IMPLEMENTATION BRIEF v1.0.1 — M0.03.g

**ROOTG01:** --continue selects newest matching top-level session by pinned public order.
**ROOTG02:** no matching launch-directory session => eventual Home, no session creation.
**ROOTG03:** preserve session/server data; truthful lifecycle/evidence/cleanup.

## Settled semantics/catalog

Continue queries limit1/orderdesc/parentID=null/directory equal to launch Location.directory. Newest is **time.updated descending then ID descending**, not creation order. Public null is literal query parentID=null. This slice documents that filter but does not claim child-exclusion runtime coverage; no public child fixture.

ONE ordered unittest, same owned profile/server. Client state fresh initially only; no tab reset between phases. Create Q/cwd, Q/other, Q/empty, configure exact source-runtime in both launch cwds.

POST /api/session JSON bodies contain title/location only, omit IDs/agent/model/prompt:

```
{"title":"ROOTG_ONE","location":{"directory":"ABS_Q_CWD"}}
{"title":"ROOTG_TWO","location":{"directory":"ABS_Q_CWD"}}
{"title":"ROOTG_OUTSIDE","location":{"directory":"ABS_Q_OTHER"}}
```

Require200/{data:SessionInfo}; use returned opaque IDs/numeric time.updated. Independently sort (time.updated,id) descending. Confirm outside decoy is newer under that order and cwd filtered list agrees with independently chosen winner. If precondition fails, report it, no guessed clock delays/manipulation.

```
GET /api/session?directory=ABS_Q_CWD&parentID=null&order=desc&limit=20
GET /api/session?directory=ABS_Q_CWD&parentID=null&order=desc&limit=1
```

Encode query values; {data:[...],cursor:{...}}. Outside excluded. Record ordering before TUI.

G01: P --server U --continue from Q/cwd,160×30, selected title in rightmost42cols + full Q/cwd/commands composer footer in same frame.
G02: same args from Q/empty, whose filtered list is empty; eventual Home Ask anything…/commands/full Q/empty. Keep same application profile/server/tabs. No typing, explicitsessionID, prompt/fork/import/model.

## Public preservation/runtime

Session get/list/detail preserve IDs/titles/location; message?limit20/inbox data[] and active data{}. GET /api/info: 200, version local/positive integer PID/string[]urls containingU; identity stable before/after. Ordinary viewed timestamps may change; viewed ack preserves time.updated.

Startup uses temporary placeholder: G02 may display transient startup error notification before Home. Retain it/streams; do not assume clean/no-toast startup, suppress warnings or accept arbitrary failure. Still normalexit0/eventualHome. No baseline fix.

Genuine source serve --stdio --hostname 127.0.0.1 --port 0, synthetic Basic opencode:SECRET/openstdin/{url}. Runtime installed before status-without-explicit-preload => stopped+LF, prefix --version => opencode vlocal+LF; exit0/empty stderr. Exact supplied bunfig/tsconfig/B/packages/cli/node_modules, actual HOME/owned roots, disabled updates/model fetching, no dotenv/providers.

## Ownership/gate

No production edits. Tester only C/rust/e2e/tests/cli-root-tui/**; coordinator execution/evidence/audit. Required G01/G02; affected F or A01 regression if shared helpers/accounting change; expand only affected checks and reuse unchanged evidence. AST/diff, canonical Bun, cleanup audit/final review. Startup 90s/quit 10s/natural server EOF 10s, client/server exit 0/no signal; fallback never establishes acceptance. Parent M0.03 open.
