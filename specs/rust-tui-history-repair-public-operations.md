# HR public test operations

Serve argument array:
```text
[BIN,"serve","--tui-compat","on","--tool-policy","none","--db",ABS_DB,
 "--directory",ABS_DIR,"--base-url",LOOPBACK_BASE_WITH_/v1,"--model","fixture",
 "--bun",BUN,"--host",HOST,"--port","0","--timeout-ms","15000","--max-steps","1"]
```
Env OPENCODE_RUST_HTTP_TOKEN: synthetic32–128 ASCII letters/digits/_/-. Isolate
TEST_HOME/XDG, remove real provider credentials. Ready stdout event ready, protocol
m2b/2, URL http://127.0.0.1:PORT; allow75s cold startup.

Agent mode: same args with agent instead of serve, omit --tui-compat and --port.
Ready event ready/protocol m2a/2. JSONL replies {id,ok:true,result}; execution event
execution.completed includes sessionID/itemID/steps. Close replies then exits0<=10s.

POST /experimental/m2/command: Bearer TOKEN, application/json, body is JSONL
command. Same reply envelope. session.history result has sessionID,messages,inbox,
lastExecution. Committed messages contain seq/role/content, user itemID, assistant
tool_calls (empty for text). Compare messages, not incidental execution status.
Poll publichistory until lastExecution.status=completed or consume SSE.

POST /api/session with {id:SID,agent:"rust",model:{id:"fixture",providerID:"rust"},
location:{directory:DIR}} returns {data:S}. POST /api/session/SID/prompt with
{id:ITEM,text:TEXT} returns {data:I}; I.time.created is the public admission time.
Direct experimental session.prompt returns sessionID/itemID without a timestamp.
For that fallback profile record old assistant.time.created through V2 messages.

Provider POST BASE_URL+/chat/completions, stream:true/messages role/content.
Standard SSE choices[0].index=0/delta.content, finish_reason=stop, separate
data: [DONE] frame. Constant identical assistant replies are permitted. No paid calls.
