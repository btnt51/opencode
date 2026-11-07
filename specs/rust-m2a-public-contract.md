# M2A public contract v1.1

Experimental first M2 slice. Full M0, HTTP adapter and separate live smoke remain gates for full M2 acceptance.

## M2A-01 Launch

`opencode-rust agent --db ABS_FILE --directory ABS_DIR --base-url URL --model NAME --bun ABS_FILE --host ABS_FILE [--timeout-ms N] [--allow-provider-env OPENROUTER_API_KEY]`

Absolute paths; existing directory; nonempty model. HTTP(S) base has no credentials/query/fragment; append `/chat/completions`. No redirects, retries, proxy environment discovery or dotenv. Bearer key read only with explicit flag. Timeout default 30000ms, range 100–60000, per HTTP step including body. Invalid/missing/duplicate arguments exit 2; initialization failure exits 1; both empty stdout and concise stderr. READY or failure within 70s (bridge construction may take 60s). READY is `{"event":"ready","protocol":"m2a/1"}`. No provider access before readiness/admission. Subsequent stdout JSONL only.

## M2A-02 JSONL

Request `id`: nonempty arbitrary string or safe integer. Session/item IDs: `[A-Za-z0-9_-]{1,64}`. Replies `{id,ok:true,result}` or `{id,ok:false,error:{code,message}}`; invalid ID becomes null. Unknown/malformed requests INVALID_REQUEST. Other request errors NOT_FOUND, CONFLICT, BUSY, LIMIT_EXCEEDED; sanitized messages.

Operations:

| op | fields | result |
|---|---|---|
| session.create | sessionID | {sessionID} |
| session.prompt | sessionID,itemID,text,resume? | {sessionID,itemID} |
| session.resume | sessionID | null |
| session.history | sessionID | History |
| session.interrupt | sessionID | null |
| close | | null |

Prompt text nonempty, at most 65536 UTF-8 bytes; resume defaults true.

## M2A-03 Persistence/admission

Isolated SQLite application_id=0x4d324131, user_version=1. Reject nonempty unrecognized databases unchanged (DB_NOT_ISOLATED); exclusive concurrent ownership fails DB_BUSY. Persist directory identity; reject mismatch. Create idempotent. Commit inbox before admission reply; start execution after reply. Delivery atomically consumes inbox and appends user message. Global item IDs: same-session retry first payload/resume wins even after delivery; cross-session reuse CONFLICT. Check idempotency before BUSY. One pending item/session, one active execution/process. All NEW admissions including resume=false BUSY during any execution without writes. Duplicates still succeed. Create/history/interrupt responsive. Any resume during active execution BUSY; idle resume without pending item null.

## M2A-04 History

`{sessionID,messages:Message[],inbox:[{itemID,text}],lastExecution:null|{itemID,status,reason,steps}}`

Status running/completed/interrupted/failed. Reason null, user/shutdown/restart or failure code. Steps count HTTP requests actually started, including failed/interrupted requests, excluding tools. Per-session seq integers begin 1 and increase.

```
user      {seq,role:"user",content,itemID}
assistant {seq,role:"assistant",content,tool_calls:ToolCall[]}
tool      {seq,role:"tool",content,tool_call_id,name:"echo"}
ToolCall  {id,type:"function",function:{name:"echo",arguments:JSON_STRING}}
```

Content string, tool-only assistant may be empty. Persist completed spans, never partial deltas. Successful assistant tool-call/result pair commits atomically before continuation. Subsequent provider request uses persisted history. Pending admit-only items require explicit resume after restart. Restart marks unfinished execution interrupted/restart, preserves committed history and performs no provider/tool replay.

## M2A-05 Provider

POST `{model,stream:true,max_tokens:256,messages,tools:[echo],tool_choice:"auto"}`. Provider messages omit storage seq/itemID, retain tool linkage. One request per step, maximum four, no retries even 429. Fragmented UTF-8/CRLF/comments/multiline SSE data, text/tool argument fragments and empty-choice usage chunks supported. Require choice index 0, at most one tool call/step, finish_reason stop/tool_calls and `[DONE]`.

Limits: stdin frame 1MiB, SSE event 64KiB, response 1MiB/step, accumulated text 64KiB/execution, serialized history 512KiB/session. Deadline/non-2xx PROVIDER_FAILED; malformed/incomplete/unsupported streams PROVIDER_PROTOCOL. Other terminal codes TOOL_FAILED, LIMIT_EXCEEDED, STORAGE_FAILED. Never expose raw provider bodies or credentials.

## M2A-06 Fixed JS tool

Sole function echo, description `Echo transformed text`; parameters `{"type":"object","properties":{"text":{"type":"string","maxLength":4096}},"required":["text"],"additionalProperties":false}`. Original text at most 4096 UTF-8 bytes. Existing owned legacy executor runs installed fixed JS plugin; before hook prefixes `JS:`. Thus 4096 original bytes produces 4099 bytes. No custom plugin flags/setup, shell/files or generic tools. Tool accompanies configured host.

## M2A-07 Events/cleanup

All execution events include sessionID,itemID:

```
execution.started
text.delta            {step,content}
tool.completed        {step,callID,name:"echo",content}
execution.completed   {steps}
execution.failed      {code}
execution.interrupted {reason}
```

Step begins 1; admission reply precedes started; exactly one terminal event. Interrupt aborts active HTTP/tool work, discards partial spans, prevents late completion; interrupted/user precedes interrupt reply. Known idle interrupt no-op. Close/EOF during execution interrupted/shutdown, cleanup owned children and exit 0 within 10s. SIGINT/SIGTERM same cleanup, nonzero exit. Cleanup bound applies before READY too.

## M2A-08 Public test operation

Tester owns only `rust/e2e/test_m2a_agent.py` and `rust/e2e/fixtures/m2a/**`. Python standard library; built CLI, configured Bun/host, temporary directories, synthetic keys, deterministic loopback HTTP. No external requests or user databases. Environment OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST contains absolute paths. Run from rust: `PYTHONPATH=e2e python3 -m unittest test_m2a_agent`.
