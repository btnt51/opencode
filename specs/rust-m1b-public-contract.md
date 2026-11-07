# Experimental M1b model bridge

This extends the M1a v6 JSONL interface. It exercises public AI SDK model objects
through the Rust supervisor and Bun host; it does not implement Rust Session Core.
Models and streams belong to one host process, not to durable Sessions.

Start with `opencode-rust bridge --bun <absolute-bun> --host <absolute-host>`.
The Rust process forwards bounded frames over child pipes and propagates child
failure. `--allow-provider-env OPENROUTER_API_KEY` explicitly preserves that one
provider credential in the host. By default provider credentials are scrubbed.
The Rust binary does not load `.env`; a Bun wrapper can load it and pass its
environment. Credentials need not appear in protocol messages.

Use the existing open request first:

```json
{"id":1,"op":"open","mode":"promise","directory":"/absolute/workspace","plugins":[]}
```

Effect mode has the same new model operations. Request IDs are strings or safe
integers; ordinary replies retain M1a's `{id,ok,result}` or `{id,ok,error}` shape.
Required fields are validated before lifecycle state. Unopened valid operations
return `INVALID_STATE`; invalid fields return `INVALID_REQUEST`.

## Models

```json
{"id":2,"op":"model.create","provider":"openai-compatible","modelID":"fixture","settings":{"baseURL":"http://127.0.0.1:8000/v1","apiKey":"fixture-key"}}
```

The reply contains `result.handle`. Providers are `openai-compatible` and
`openrouter`; settings follow their public model factories. Compatible models
require an absolute HTTP(S) baseURL. The local example uses a synthetic API key;
the bridge supplies no implicit credentials. OpenRouter routing options are flat settings,
for example `settings.provider.sort` and `settings.provider.max_price`.

The following fields are reserved both directly in settings and in settings.body:
`model`, `messages`, `stream`, `max_tokens`, `max_completion_tokens`, `tools`,
`tool_choice`. Their presence, including null, is invalid. If supplied, body must
be a non-null object. Unrelated body fields remain available.

Handles are opaque and process-specific. There may be 64 live model handles.
`model.release` takes `handle` and returns null. Unknown, released, or foreign
handles return `INVALID_HANDLE`; releasing an active model returns `RESOURCE_BUSY`.

## Streams and controls

```json
{"id":3,"op":"stream.start","handle":"HANDLE","prompt":"Hello","maxTokens":512,"timeoutMs":45000}
```

Wait for `result.stream` before consuming events. One stream may be active per
host. Optional maxTokens is an integer from 1 to 512, default 512; timeoutMs is
an integer from 1 to 45000, default 45000. Caching is disabled. Optional tools are
`{name,description?,inputSchema}` JSON objects; a required toolChoice is
`{type:"tool",name}` naming one of those tools. The bridge reports tool calls and
never executes them.

Events use `{stream,seq,event}` with contiguous sequence numbers starting at zero:

- Text: `{type:"text-delta",text}`.
- Tool: `{type:"tool-call",id,name,input}`.
- Finish: `{type:"finish",reason,usage:{inputTokens?,outputTokens?,totalTokens?}}`.
- Exactly one terminal event: `{type:"end",status:"completed"|"cancelled"|"failed",error?:{code,message}}`.

Finish reason is the SDK's normalized reason. Completed means a provider finish
was observed and iteration ended; callers can additionally require reason `stop`
for an ordinary text-answer qualification. Other SDK event types are omitted.

`stream.cancel` takes `stream`. The cancelled end precedes its successful null
reply, after which that stream emits nothing further. Unknown or finished streams
return `INVALID_HANDLE`. The model can be reused after cancellation. A competing
stream start returns `RESOURCE_BUSY`. Close and input EOF cancel active generation
and await cleanup; the close reply follows stream termination and cleanup.
Cooperative cancellation and cleanup are bounded by five seconds; cleanup failure
terminates the host with a nonzero status.

## Limits and errors

Each UTF-8 JSONL frame is limited to 1048576 bytes excluding LF. An oversized frame
is fatal: null-ID `FRAME_TOO_LARGE`, nonzero exit, child termination/reaping.
Projected stream output is limited to 8 MiB, including serialized event records,
LF delimiters, and the terminal event. Exceeding the stream budget ends with
`LIMIT_EXCEEDED`. Writes apply pipe backpressure.

Model creation failures use `MODEL_FAILED`; provider failures or missing finish
use `STREAM_FAILED`; stream deadlines use `TIMEOUT`. New error messages are
sanitized and do not include provider bodies, credentials, settings, or stacks.
This experimental bridge does not establish process-death recovery, full-duplex
callback reentry, clustered ownership, legacy-plugin adapters, or embedded/Workerd
compatibility.
