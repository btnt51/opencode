# M2B public contract v1.0

M2A [v1.1](rust-m2a-public-contract.md) plus [v1.2 addendum](rust-m2a-public-addendum.md) remain normative for commands, persistence, provider behavior, tools and execution events. This is an explicitly experimental HTTP transport, not V2 wire compatibility or full M2 acceptance.

## M2B-01 Launch

```
opencode-rust serve --db ABS_FILE --directory ABS_DIR
  --base-url URL --model NAME --bun ABS_FILE --host ABS_FILE
  [--timeout-ms N] [--allow-provider-env OPENROUTER_API_KEY] [--port N]
```

Inherited flags retain M2A validation. Port is decimal digits 0–65535, default 0 (available port). Missing/duplicate/unknown flags invalid. Bind exclusively IPv4 127.0.0.1; no bind-address flag. Required OPENCODE_RUST_HTTP_TOKEN: 32–128 ASCII characters matching `[A-Za-z0-9_-]+`. Missing/invalid token is argument error. No dotenv; never expose token in readiness/responses/diagnostics.

Invalid configuration exits 2; initialization/bind failure exits 1; both empty stdout, concise sanitized stderr. Successful uncancelled startup within 70s emits exactly one flushed JSONL record `{"event":"ready","protocol":"m2b/1","url":"http://127.0.0.1:PORT"}`. HTTP ready at emission; no further normal stdout. No provider request before admission. Stdin including EOF ignored throughout startup/execution.

## M2B-02 HTTP/authentication

HTTP/1.1 cleartext loopback. All application routes require exactly one Authorization header value `Bearer TOKEN` matching configured token. Missing/wrong/duplicate => 401, WWW-Authenticate: Bearer, `{"id":null,"ok":false,"error":{"code":"UNAUTHORIZED","message":"UNAUTHORIZED"}}`. Authenticate before route/body interpretation. Authenticated request with any Origin =>403/FORBIDDEN, no CORS headers.

| Method/path | Behavior |
|---|---|
| POST /experimental/m2/command | One M2A JSON command object |
| GET /experimental/m2/events | SSE subscription |

Query strings =>400/INVALID_REQUEST. Unknown paths including /api/... =>404/NOT_FOUND. Other methods on known path =>405/METHOD_NOT_ALLOWED, appropriate Allow header. POST Content-Type application/json, optionally charset=utf-8, case insensitive. Missing/other media types or nonidentity Content-Encoding =>415/UNSUPPORTED_MEDIA_TYPE. Support ordinary Content-Length and chunked bodies.

Commands/replies preserve M2A JSON schemas and IDs. Status mapping: success200; INVALID_REQUEST400; NOT_FOUND404; BUSY/CONFLICT409; LIMIT_EXCEEDED413; STORAGE_FAILED500; adapter capacity exhaustion or SERVER_FAILED503. All application JSON responses application/json; messages may equal sanitized code. Adapter errors id=null. Malformed JSON INVALID_REQUEST; oversized body LIMIT_EXCEEDED without parsing ID. Malformed HTTP may generic400 or connection closure, never a command.

## M2B-03 Durability/correlation

All six M2A operations available: session.create/prompt/resume/history/interrupt and close. No automatic session creation or alternate DB. Persistence, retry precedence, identity validation and limits exactly M2A v1.2. Concurrent requests with identical transport IDs remain independent; item IDs retain durable idempotency meaning. Successful admission means committed. Dispatch admission response before routing execution.started; receipt order across network connections unspecified.

## M2B-04 SSE

Success200, Content-Type text/event-stream, Cache-Control no-cache. Flush initial frame:

```
event: connected
data: {"protocol":"m2b/1"}

```

Consuming connected establishes subscription before subsequent command. Execution events use event name and exact M2A JSON payload, e.g.:

```
event: execution.started
data: {"event":"execution.started","sessionID":"s","itemID":"i"}

```

Preserve per-subscriber event order; no command replies/readiness as execution events. Live only, no SSE id/replay. Nonempty Last-Event-ID =>400/INVALID_REQUEST. Reconnect sees future events. Heartbeat comments allowed and ignored by clients.

## M2B-05 Disconnection/interruption

Disconnecting HTTP/SSE never cancels admitted execution or shuts down server. Complete submitted command may commit despite lost response; reconcile by durable item retry/history. Incomplete bodies perform no operation. Explicit interrupt retains M2A semantics; successful response follows interruption decision and terminal-event routing, but receipt order across sockets unspecified.

## M2B-06 Shutdown

Authenticated close succeeds null; stop admissions, interrupt active work shutdown, close streams, clean/reap owned processes and exit0 within10s of complete command. Open/stalled clients cannot extend bound; close reply/final SSE delivery best effort. SIGINT/SIGTERM same cleanup <=10s including before readiness, exit nonzero; no READY after shutdown begins. Unexpected execution-service failure =>pending writable commands503/SERVER_FAILED, stop listener, cleanup and nonzero exit<=10s. Never invent successful outcomes.

## M2B-07 Bounds

- Maximum32 accepted connections; excess may close immediately.
- Maximum16 submitted unresolved commands; excess503/BUSY.
- Maximum4 SSE subscribers; excess503/BUSY.
- Request body maximum1MiB decoded bytes; header section16KiB (excess431 or close).
- Complete headers within5s of acceptance; body within5s after headers. Timeout408/REQUEST_TIMEOUT or close, no incomplete command execution.
- Per-subscriber pending output maximum256frames and1MiB; overflow disconnects subscriber. Subscriber failure cannot block other subscribers/commands. Reconcile event loss through history.
- Stalled client writes expire<=5s; idle SSE heartbeats at least once/second permit stalled subscriber retirement.
- Inherited execution/provider/history/tool bounds unchanged.

Exact TCP-buffer saturation and numerical RSS thresholds are not acceptance tests; queue bounds reviewed directly.

## M2B-08 Qualification/test operation

Full V2 clients/location routing/general plugins/permissions/parallel execution remain later migration obligations. Full M0 and separate live smoke required before full M2 acceptance. Required regression:129 bridge/bootstrap and33 M2A cases.

Tester owns only rust/e2e/test_m2b_http.py and rust/e2e/fixtures/m2b/**. Python standard library; temporary dirs, synthetic tokens/keys, deterministic loopback provider; no external requests, user DBs or dotenv. Absolute env OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Run from rust: `PYTHONPATH=e2e python3 -m unittest test_m2b_http`.
