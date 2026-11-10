# RUST-TUI-MVP — shared public annex v1

## Launch

Existing native serve arguments plus `--tui-compat on`, requiring
`--tool-policy none`. Ready JSON supplies loopback URL. `/api` requires Basic
username opencode/password OPENCODE_RUST_HTTP_TOKEN; incorrect/missing auth 401.
Experimental routes retain existing Bearer contract. Explicit remote TUI
connection never calls installed service manager. Launcher cleans owned server
on TUI exit. Demo streams multiple chunks of `Rust TUI demo: <last user text>`.

## Values

`L={directory:D,project:{id:P,directory:D,canonical:D}}`; D is configured absolute
directory, P stable project ID. `M={id:configuredModel,providerID:"rust"}`.
`Z={input:0,output:0,reasoning:0,cache:{read:0,write:0}}`. These zero usage/pricing
values are unavailable measurements, not measured consumption. Times are Unix ms.
Page without further results is `{data:[...],cursor:{}}`.

One visible primary agent rust and one enabled text-input/text-output model M,
capabilities.tools=false, output limit 256; provider rust. Names/descriptions
identify experimental text-only backend. AgentInfo, ModelInfo, ProviderInfo and
ModelDefaultOutput follow the documented exported public @opencode/client types;
they may be exercised through public client imports without reading source.
Fixed selection: same model/agent accepted; other selections fail unchanged.
IDs preserve client inputs where applicable and are stable after restart.

## Startup reads

| GET path | Response |
| --- | --- |
| /api/info | {version:string,pid:number,urls:[serverURL],paths:{tmp:string}} |
| /api/location | L |
| /api/fs/list | {location:L,data:[]} |
| /api/project | [] |
| /api/vcs | {location:L,data:{branch:{}}} |
| /api/config | [] |
| /api/agent | {location:L,data:[AgentInfo]} |
| /api/model | {location:L,data:[ModelInfo]} |
| /api/model/default | configured default in public ModelDefaultOutput format |
| /api/provider | {location:L,data:[ProviderInfo]} |
| /api/plugin, /api/command, /api/integration, /api/mcp, /api/reference, /api/skill, /api/shell, /api/websearch/provider | {location:L,data:[]} |
| /api/mcp/resource | {location:L,data:{resources:[],templates:[]}} |
| /api/form, /api/permission/request | {location:L,data:[]} |

Empty inventories advertise unsupported capabilities, not filesystem/coding
discovery. They must not imply tools/integrations are available.

## Sessions

| Method/path | Input | Response |
| --- | --- | --- |
| POST /api/session | {id?,title?,agent?:"rust",model?:M,location?:{directory:D}} | {data:S} |
| GET /api/session | public list query including directory,parentID,limit/order | page of S |
| GET /api/session/active | — | {data:{[sessionID]:{type:"running"}}} |
| GET /api/session/:s | — | {data:S} |
| POST /api/session/:s/agent | {agent:"rust"} | 204 |
| POST /api/session/:s/model | {model:M} | 204 |
| POST /api/session/:s/view | {idle?:boolean} | 204 |
| POST /api/session/:s/prompt | {id?,text,delivery?:"steer" or "queue",resume?} | {data:I} |
| GET /api/session/:s/message | public message pagination query | page of messages |
| GET /api/session/:s/inbox | — | {data:[I...]} |
| GET /api/session/:s/form | — | {data:[]} |
| GET /api/experimental/session/:s/terminal | — | {data:[]} |
| POST /api/session/:s/interrupt | — | 204 |

```text
S={id,projectID:P,agent:"rust",model:M,cost:0,tokens:Z,
   time:{created,updated},location:{directory:D},title?}
I={id,sessionID,time:{created},type:"user",payload:{text},delivery:"steer"|"queue"}
User={id,type:"user",time:{created},text}
Assistant={id,type:"assistant",agent:"rust",model:M,
 time:{created,completed},content:[{type:"text",text}],finish:"stop"}
```

One execution at a time. New active admissions return 409, not pretend steering.
Text nonempty, <=65536 UTF-8 bytes. Same-session duplicate ID retains first
payload; cross-session reuse conflicts. Nonempty attachments/unsupported operations
fail clearly. Invalid input 400; unknown session 404; conflict 409; unsupported
feature 501. Error has sanitized concise message; never raw provider body/key/password.

## Streaming

GET /api/event returns SSE, first data:
`{"id":"evt_connected","type":"server.connected","data":{}}`.
Subsequent events follow public OpenCodeEvent envelopes
`{id,created,type,data,location?}` plus public durable fields when required.

| Type | Data |
| --- | --- |
| session.created | public SessionCreated data |
| session.inbox.enqueued | {sessionID,inboxID,item:{type:"user",payload:{text},delivery}} |
| session.inbox.delivered | public delivery data identifying session/inbox |
| session.execution.started | {sessionID} |
| session.step.started | {sessionID,assistantMessageID,agent:"rust",model:M,started} |
| session.text.started | {sessionID,assistantMessageID,ordinal:0} |
| session.text.delta | {sessionID,assistantMessageID,ordinal:0,delta} |
| session.text.ended | {sessionID,assistantMessageID,ordinal:0,text} |
| session.step.ended | {sessionID,assistantMessageID,finish:"stop",cost:0,tokens:Z} |
| session.execution.succeeded | {sessionID} |
| session.step.failed / session.execution.failed | public error data with sanitized {type,message} |
| session.execution.interrupted | {sessionID,reason:"user" or "shutdown"} |

Admission echoes precede execution; deltas precede completion. Message IDs agree
across events/history. One terminal execution outcome settles active status.
Reopening reads committed history without replaying provider work. Interrupted
partial assistant text does not appear in committed history.

## Public test operation details

Start the server with this argument array (paths supplied by coordinator):

```text
[OPENCODE_RUST_BIN, "serve", "--db", ABS_DB, "--directory", ABS_DIR,
 "--base-url", FIXTURE_BASE_WITH_/v1, "--model", "fixture",
 "--bun", OPENCODE_BUN, "--host", OPENCODE_BRIDGE_HOST,
 "--port", "0", "--timeout-ms", "15000", "--max-steps", "1",
 "--tool-policy", "none", "--tui-compat", "on"]
```

OPENCODE_RUST_HTTP_TOKEN is 32–128 ASCII letters/digits/underscore/hyphen. First
stdout JSON has event=ready and url=http://127.0.0.1:PORT; extra fields allowed.
Existing graceful close is POST /experimental/m2/command with Bearer TOKEN,
application/json and {id:"close",op:"close"}; server then exits 0.

Provider POST is BASE_URL + /chat/completions, JSON includes model, stream:true,
messages with role/content. Prior committed user/assistant content appears in
order before new user; extra system messages/request fields allowed. Fixture SSE
uses choices[0].delta.content, terminal finish_reason=stop and data: [DONE].
Failure is asserted at terminal execution outcome; admission may succeed first.
OPENCODE_TUI_PRELOAD may be a module specifier such as @opentui/solid/preload.

## Launcher CLI (same interface as tester brief v1.1)

`bun --no-env-file rust/tools/tui-mvp.ts --demo --db ABS_FILE --directory ABS_DIR
[--session ID] [--prompt TEXT]`. Session/prompt forward to retained TUI CLI.
Live mode omits --demo, requires --model NAME and nonempty OPENROUTER_API_KEY.
Optional --base-url defaults to https://openrouter.ai/api/v1. --help exits 0
without launching. Invalid arguments exit 2; runtime/credential failures are
concise nonzero stderr. Child CLI receives OPENCODE_PASSWORD and --no-env-file.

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
