# Shared public fixture contract v1.1.0 — ROOTH01–04

This companion applies to both implementation and tester briefs. It adds exact
wire details without changing scenarios or acceptance. All state and credentials
are synthetic and owned; no external provider is contacted.

## Registration/config

Write Q/config/opencode.json; OPENCODE_CONFIG_DIR=Q/config, before starting server.
The provider package is built in: no HTTP registration/install/download.

```json
{
  "model": "rooth/local",
  "default_agent": "rooth",
  "compaction": {"auto": false},
  "agents": {
    "rooth": {"mode": "primary", "model": "rooth/local", "system": "Return plain text.", "steps": 1},
    "title": {"disabled": true}
  },
  "providers": {
    "rooth": {
      "package": "@opencode/ai/providers/openai-compatible",
      "settings": {"apiKey": "synthetic-rooth-key", "baseURL": "LOCAL_PROVIDER_URL/v1", "transport": "http"},
      "models": {"local": {"capabilities": {"tools": false, "input": ["text"], "output": ["text"]}, "limit": {"context": 65536, "output": 256}}}
    }
  }
}
```

Replace only LOCAL_PROVIDER_URL with the owned fixture address. Provider config
and full request bodies may contain synthetic credential/system values: redact
public copies; retain private source bytes/hashes where required.

## Catalog preflight

Encode query key/value, e.g. with URL encoding:

```
GET /api/agent?location%5Bdirectory%5D=ENCODED_Q_CWD
GET /api/model?location%5Bdirectory%5D=ENCODED_Q_CWD
```

Both200 `{location:{directory:ABS_Q_CWD,...},data:[...]}`.
Required agent `{id:"rooth",mode:"primary",hidden:false,steps:1,model:{providerID:"rooth",id:"local"},...}`.
Disabled title is ABSENT from inventory, not an entry with a disabled flag.
Required model `{id:"local",modelID:"local",providerID:"rooth",enabled:true,capabilities:{tools:false,input:["text"],output:["text"]},...}`.
Other entries/fields allowed. No provider requests before client launch.

## Provider streaming

Only POST /v1/chat/completions is allowed. Return200 text/event-stream.
Each JSON event is `data: JSON\n\n`; first event:

```json
{"id":"root-h","object":"chat.completion.chunk","created":1,"model":"local","choices":[{"index":0,"delta":{"role":"assistant","content":"STREAM_FIRST "},"finish_reason":null}]}
```

Flush and block on bounded visible-partial barrier. Test must observe STREAM_FIRST
in real VT before releasing completion. Then emit:

```json
{"id":"root-h","object":"chat.completion.chunk","created":1,"model":"local","choices":[{"index":0,"delta":{"content":"STREAM_LAST"},"finish_reason":null}]}
{"id":"root-h","object":"chat.completion.chunk","created":1,"model":"local","choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":10,"completion_tokens":4,"total_tokens":14}}
```

Finish `data: [DONE]\n\n`, close response. No tool calls/other provider routes.
Usage is synthetic fixture metadata, not measured model consumption. Title-disabled,
compaction-disabled, steps1 successful profile must yield exactly one request.

## Public durable state

```
GET /api/session?directory=ENCODED_Q_CWD&parentID=null&order=desc&limit=20
```

200 `{data:[SessionInfo...],cursor:{...}}`; H01 initially empty -> exactly one
session after successful admission; H02 keeps seeded ID.
GET /api/session/:id -> `{data:SessionInfo}` with id/location.directory, agent rooth,
model `{providerID:"rooth",id:"local"}`. H02 title remains ROOTH_PROMPT.

```
GET /api/session/:id/message?order=asc&limit=20
```

`{data:[Message...],cursor:{...}}`. User `{id:string,type:"user",time:{created:number},text:CASE_INPUT,...}`.
Completed assistant `{id:string,type:"assistant",agent:"rooth",model:{providerID:"rooth",id:"local"},time:{created:number,completed:number,...},content:[{type:"text",text:string},...],finish:"stop",...}`.
Exactly one user with exact case input and one completed assistant text-concatenation
STREAM_FIRST STREAM_LAST, no error; allow other bookkeeping message types.
GET /api/session/:id/inbox -> `{data:[]}`; GET /api/session/active -> `{data:{}}`.
GET /api/info ->200/version local, positive PID and URL string array containing owned
server URL; compare identity across observation/quit. These are wire envelopes.

## v1.0.2 — Location activation before catalogs

Before plugin/agent/model reads, authenticate GET
/api/integration?location%5Bdirectory%5D=ENCODED_Q_CWD. This real public read waits
for plugin activation without creating a session/TUI/provider request; same-server
Location remains retained, no long-lived connection required. Require200 complete
JSON {location:{directory:ABS_Q_CWD,...},data:[...]}. Retain inventory, not unrelated
membership/order. Maximum5 attempts,10s each;200ms after valid503 only. First
valid200 ends retries; malformed/transport/unexpected-status/exhaustion fails setup.
Retain every attempt. Then GET /api/plugin with same location query:200
{location:{directory:ABS_Q_CWD,...},data:[{id:string,state:{status:string,...},...}]}.
Require opencode.config.agent and opencode.config.provider state.status active;
no plugin may have status failed. Then previous agent/model/title checks; provider
requests still0. If catalogs remain absent, report setup failure, not H01 behavior.
Preserve r1 unchanged: no TUI launched and no functional H01/H02 outcome observed.
Scenarios/stream/durable/count criteria remain unchanged.

## v1.0.3 — retryable activation 503

Retry only complete JSON OBJECT 503 with code service_starting or service_stopping.
Retain extra fields/headers. This lifecycle error is not a location/data envelope;
no readiness PID/version fields required. service_failed, unknown code, non-object
or malformed503 fails setup immediately. The same five-attempt/10s/200ms limits
apply. Successful200 still requires the integration location/data envelope.

## v1.0.4 — required model identity fields

SessionInfo and assistant model references must have providerID rooth and id local.
Additional variant:string is allowed, including default; validate its type when
present. Do not require exact equality to a two-key dictionary. No other scenario,
provider-count, streaming, durability or completion criteria change. Preserve prior
failed assertion/executed source; do not retroactively mark its producer passed.

## v1.1.0 — reference qualification and explicit Rust target delta

This supersedes acceptance interpretation, preserving both reference profiles and
their original results. ROOTH01 characterizes pinned bare Home faithfully: its
observed zero-admission/provider timeout/fallback is FUNCTIONAL FAILURE, never PASS.
ROOTH02/03 require corrected H02 positive streaming/durable/count qualification.
ROOTH04 requires truthful provenance/process outcomes/cleanup limitations.

ROOTH05 (new target requirement): current C TUI with verified Rust backend must pass
both existing public tests test_launcher_help_and_demo_with_real_pty and
test_tui_prompt_waits_for_agent_and_model_bootstrap. Ordinary bare --prompt must
automatically answer without Enter or implicit --session. Delayed genuine bootstrap
permits no premature admission/provider call; after release exactly one session
creation/admission/completion/provider request. Bind current entry/launcher/test
and verified Rust binary identities. No production edit indicated.

Coordinator executes these existing target tests. Target source ownership unchanged;
this public tester must not read/edit those target test sources. Their SIGTERM
cleanup proves functional startup, NOT normal target quit. Retain actual cleanup
method/external resource evidence. H02 supplies its own reference normal-exit proof;
H01 failure does not.

M0.03.h closure requires all of: H01 failure characterization, H02 positive proof,
both ROOTH05 target proofs, static/canonical checks, cleanup audit, final review.
Report these distinct categories, never aggregate all startup cases passed. Immutable
baseline bug is not changed. Parent M0.03/broader parity remain open.
