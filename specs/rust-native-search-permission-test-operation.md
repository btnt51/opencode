# M4.07.c1 public test operation v1.0.3

Tester reads ONLY its public brief/corpus/this operation document and approved
rust-native-jsonl-agent-api.md. No production/other-test/helper/private DB/capture
inspection. Normal import/call approved Agent permitted; Root hashes that module.
Tester authors runnable tests, executes AST/static only; Root runs all applications.

CLI/env in tester brief. Register each ACTUAL Agent before start; config/DB under
artifact tempdir, not reset project. Distinct fresh DB/projectID per independent
flow avoids accidental saved grants. Same DB/projectID for declared restart only.
Root supplies absolute RG path. External fixture is PROJECT_DIR.parent/external;
PROJECT_DIR/outside-link points there. Root initializes Git; tester must not reset it. User code outside these fixtures never read.

Provider: ThreadingHTTPServer127.0.0.1:0, POST /v1/chat/completions. First response
OpenAI SSE common {id:'fixture',object:'chat.completion.chunk',created:1,model:
'local-search-permission'}, choice index0 delta{role:'assistant',tool_calls:[{index:0,
id:CALL_ID,type:'function',function:{name:glob|grep,arguments:JSON_STRING}}]}, then
empty delta/finish_reason:'tool_calls'/usage{prompt_tokens:10,completion_tokens:5,
total_tokens:15}, then data:[DONE]. Text continuation emits SEARCH_DONE (or newest
fresh marker NEXT_DONE), finish_reason stop. Record actual bodies/responses/window.
Match newest user input, matching assistant-call/result IDs; no historical first
result shortcut. Do not assume provider arrival immediately after prompt admission.

JSONL normal {id,ok,result}; failures {id,ok:false,error:{code,message}}.
- session.create {sessionID,permissions?:Rule[]} ->{sessionID}.
- session.prompt {sessionID,itemID,text,resume:true}->{sessionID,itemID}.
- session.history {sessionID}->{sessionID,messages,inbox,lastExecution,...}.
  lastExecution {itemID,status:running|completed|interrupted|failed,...}.
  Terminal set completed|interrupted|failed; require completed for success/recoverable
  tool errors, interrupted for plain reject/explicit interrupt. failed is not a
  substitute for these expected outcomes. Match itemID/current window.
- session.interrupt {sessionID,awaitSettlement:true}->{interrupted:boolean}.
- close {} ->null (normally via Agent.close).
- permission.request.list {} ->Request[].
- session.permission.list {sessionID} ->Request[].
- session.permission.get {sessionID,requestID}->Request.
- session.permission.reply {sessionID,requestID,decision:once|always|reject,message?}->null.
- permission.saved.list {projectID?}->Saved[].
- permission.saved.remove {savedID}->null.
Saved {id,projectID,action,resource,time:{created,updated}}; stale/wrong-owner request
PERMISSION_NOT_FOUND. Unknown saved removal idempotent. Without config lists[],
other permission controls and explicit Session permissions PERMISSION_DISABLED.
Session/item IDs ASCIIalnum/_/-≤64, text nonempty≤65536UTF8. Config
{projectID:string,agentRules:[{action,resource,effect:allow|ask|deny}]}.

Tool history fields role:'tool',tool_call_id,name,content,output,isError,metadata.
Completion event tool.completed has sessionID,itemID,callID,name,content,output,
isError,metadata. permission.asked/replied are distinct permission lifecycle events.
Do not require assistant history while pending; use request.source then final history.

Ordinary Session replies15s; permission controls2s; READY70s; natural close10s.
One absolute15s settlement deadline from relevant admission/decision acknowledgment,
passed unchanged to every history read, no extra2s cap or restart. Persist every
received poll before next; running is neither success nor failure. Close reply.ok,
exit0≤10s/no fallback/no errors and all cleanup flags must pass. Independently try
all remaining cleanup even if prior step fails; provider shutdown/socket/thread
attempts independent. Preserve partial public frames, history/windows and failures.

Save original-comparison-inputs.json version1.0.0 with literal25calls/rules/decisions/
reset recipe/expected values before execution. Actual traces/timings must remain
separate. Persist before assertions and independent finalization paths. Root owns
provenance and normal-serve HTTP/SSE: same existing permission routes, synthetic
Bearer/Basic, real pending from model, reply204, stale404, auth401, source mapping.
No new IPC/test framework. Do not delete persistent fixtures before Root comparison.


Native JSONL event discriminator is `event` (not `type`). Parsed Agent.events
entries are {at,frame}; e.g. frame={event:"tool.completed",sessionID,itemID,callID,
name,content,output,isError,metadata}. Permission ask frame is
{event:"permission.asked",id,sessionID,action,resources,save,source,metadata}; replied
frame is {event:"permission.replied",sessionID,requestID,reply:"once"|"always"|"reject"}.
Original HTTP/SSE envelopes may use type/data; that is Root's comparison mapping,
not the Native JSONL shape. Public request.source.id is callID; source.messageID
is the eventual assistant message's separate opaque ID.

Assistant history shape: {role:"assistant",id,content,tool_calls:[{id,type:"function",
function:{name,arguments:JSON_STRING}}],...}. Match request.source.messageID to
assistant.id and request.source.id to matching tool_calls[].id, then tool-message
tool_call_id. Assistant content may be empty for a tool-only message.


## Amendment v1.0.1 — structured messages and test-operation identity

For runtime denial/feedback, Native output is {type:"error",code,message},
isError:true. Code PERMISSION_DENIED for denial, PERMISSION_CORRECTED for feedback.
Glob output.message is `Unable to find files matching PATTERN`; grep is
`Unable to grep for PATTERN`. Thus G denial leaf is
`Unable to find files matching cases/a.txt`, GS is `Unable to find files matching a.txt`,
R is `Unable to grep for needle`. Model content is asserted separately: configured
deny wraps permission.rejected / Permission denied: TOOL; feedback wraps
 tool.execution / the corresponding leaf. Do not equate distinct output/model messages.
No production change merely to satisfy an unsupported output.message assumption.

session.interrupt(awaitSettlement:true) is an ordinary Session operation with15s
limit; permission list/get/reply controls remain2s. Same-DB restart preserves exact
model, baseURL and other recovery-bound configuration identities. Keep the same
owned provider server/endpoint alive across Agent close/restart; update declared
response routes as necessary. Changed-endpoint restart does not satisfy the flow.
Preserve recovery mismatch protection, all12flows/25calls, cleanup and prior checks.

Provider-role tool messages carry {role:"tool",tool_call_id,content,...}; assert
exact correlated content and call ID. Native projection-only output/metadata/
isError are excluded from provider messages. Compare those fields between durable
tool row and tool.completed, not against nonexistent provider fields.


## Amendment v1.0.2 — flow11 idle boundary

After same-DB restart verifies no pending/saved request, call
session.awaitIdle {sessionID:S} with one15s deadline; require {ok:true,result:null}
before admitting fresh NEXT. Persist reply/timing. Then verify fresh item identity,
its new provider request and NEXT_DONE. Original counterpart uses authenticated
POST /api/experimental/session/S/wait ->204 before fresh admission.
This synchronizes the fixture with existing managed recovery/default-steer semantics;
it does not add recovery coverage, change root accounting or expand deadlines.
All12flows/25calls and prior v101 assertions remain unchanged.


## Amendment v1.0.3 — Original observation transport

Native expectations and tests remain unchanged. G omits path; its exact pending
metadata is {"root":".","hidden":false,"limit":10}, with valid list/get responses.
Coordinator-owned Original comparison may use authenticated permission.asked SSE
when its list endpoint returns the recorded400 for omitted optional metadata.
Subscribe and await server.connected before admission, match data by Session and
source.id, then reply using data.id (not outer event ID) via real HTTP. Require
empty pending list after settlement. Retain400 and event evidence separately;
missing/disconnected event evidence cannot qualify. No arguments, counts, Native
assertions, deadlines or ownership change.
