# M4.07.c2 public test operation v1.0.0

Read only shell-permission public brief, corpus JSON, this document and approved Agent API. Public permission operations/framing: rust-native-permission-test-operation.md; use documented normal Agent calls, never inspect helper source. Native event discriminator event; Agent.events entries {at,frame}. Call/source.id and tool.completed.callID correlate; source.messageID matches assistant.id after settlement. Assistant calls use tool_calls with function.arguments JSON string. Tool history carries content/output/isError/metadata; provider role:tool exposes content+tool_call_id only, not Native-only fields.

Provider is owned ThreadingHTTPServer on127.0.0.1 ephemeral port, OpenAI-compatible POST/v1/chat/completions SSE. Exact corpus call then SHELL_DONE on matching result, fresh newest user marker NEXT_DONE first. Persist requests/responses/windows and literal expected manifest before execution. No paid/external models. Wait for current provider arrival. Recoverable errors complete with SHELL_DONE; plain reject/interrupt have no ordinary continuation. Future prompt in same process/Session retains exact aborted/error content. Case16 interrupt after current READY stdout and tool.started, wait3s from command start to exclude delayed marker; include child cancellation result/cleanup evidence. Case18 closes while pending naturally; no new restart claim coverage.

Root supplies persistent owned PROJECT/markers and PROJECT/sub dir empty, outside-link→EXTERNAL; root snapshots/resets before each side. Do not delete fixtures or inspect other paths. Expected only markers/redirect.txt addition after successful case3; denied/cancelled markers must stay absent. Use independent fresh permission state except declared same-Session1/10 and sameDB11/12. Preserve provider baseURL/model/config across restart; awaitIdle before fresh independent admission. Empty/saved grant checks are explicit per corpus; once never saves. Case11/12 exactly one shell/git --version * grant, no duplicate.

For successful cases check exact stdout/stderr(empty), exit0/signalnull/all flagsfalse and events/history/provider result correlation. Git stdout one git version line, Root compares exact same installed Git bytes. Case6 exact supplied absolute project/sub dir newline. Before approval check no correlated tool.started/output/completed/provider continuation or filesystem effect. Requests action shell, exact ordered arrays incl duplicates, metadata absent. Hidden case8 not advertised; forced call recoverable no request/child; runtime deny9 remains advertised. Case15 stale reply PERMISSION_NOT_FOUND. Record permission replies, terminal correlation and fresh followups before assertions.

Use established15s Session/settlement,2s permission,70s READY,10s strict naturalclose deadlines. Independent Agent.close/provider shutdown/socket close/thread join/readers/pipes/DB cleanup, retaining failures/partial traces. Tester executes AST only; Root executes all actual tests, HTTP/SSE and Original. Source18 comparisons use same literal commands/inputs/decisions after Native reset. Source success output envelope differs; compare expected bytes/exit/effects, error content exact. Authentic SSE may supply current permission request for a recorded Original pending-list serialization400; retain failure and use real reply endpoint, valid empty list afterward. No adding optional arguments to hide Source failures. Guard19/20 Native-only disclosed.


## Public JSONL control shapes (existing API)

Use documented Agent.send(OP, **fields), returning {id,ok,result} or
{id,ok:false,error:{code,message}}. Agent starts with READY before operations.
- session.create {sessionID,permissions?:Rule[]} -> {sessionID}.
- session.prompt {sessionID,itemID,text,resume:true} -> {sessionID,itemID}.
- session.history {sessionID} -> {sessionID,messages,inbox,lastExecution,...};
  lastExecution {itemID,status:running|completed|interrupted|failed,...}.
  Match current itemID. Success/recoverable errors completed; plain reject and
  explicit interrupt interrupted. Do not accept failed as expected interruption.
- session.interrupt {sessionID,awaitSettlement:true} -> {interrupted:boolean}.
- session.awaitIdle {sessionID} -> null.
- permission.request.list {} -> Request[].
- session.permission.list {sessionID} -> Request[].
- session.permission.get {sessionID,requestID} -> Request.
- session.permission.reply {sessionID,requestID,decision:once|always|reject,message?} -> null.
- permission.saved.list {projectID?} -> Saved[].
- permission.saved.remove {savedID} -> null.
Saved={id,projectID,action,resource,time:{created,updated}}. Stale/wrong-owner
request returns PERMISSION_NOT_FOUND. Permission controls retain2s limit.
Session/item IDs ASCIIalnum/_/- up to64 chars, text nonempty up to65536UTF8 bytes.

Natural close case18 closes the AGENT process via documented Agent.close(),
not a Session-close operation. The underlying JSONL op is close {} -> null.
Require its actual receipt: successful ok reply, natural exit0 within10s, no
fallback/errors, readerStopped/reaped/stdinClosed/stdoutClosed all true.
Manual close receipts used for restart/case18 must be retained, not overwritten
by an idempotent later cleanup. Attempt provider/database/other cleanup independently.

Case10 is a fresh tool execution in case1's SAME Session. It MUST ASK AGAIN,
then choose once; this is not idempotent prompt replay. Saved list stays empty.


## Public Request and event records

Shell Request={id:string,sessionID:string,action:"shell",resources:string[],
save:string[],source:{type:"tool",messageID:string,id:string}}. metadata is absent
for shell. id is generated permission request ID, source.id is model tool call ID,
source.messageID is separate assistant message ID. Both ordered arrays match the
case, including duplicates. Send requestID=Request.id when replying/getting.

Agent.events records are {at,frame}; Native frame discriminator is event.
- permission.asked frame={event:"permission.asked",...Request}.
- permission.replied frame={event:"permission.replied",sessionID,requestID,
  reply:"once"|"always"|"reject"}.
- tool.started frame={event:"tool.started",sessionID,itemID,step,callID,
  name:"shell",pid:number}. This is actual OS child-start evidence.
- tool.output frame={event:"tool.output",sessionID,itemID,step,callID,
  name:"shell",stream:"stdout"|"stderr",text:string}. Concatenate current-call
  stream text; do not confuse text with final result content.
- tool.completed frame includes event:"tool.completed",sessionID,itemID,step,
  callID,name:"shell",content:string. Success content serializes the contracted
  Native result JSON. Recoverable error additionally has structured output
  {type:"error",code,message},isError:true. Error content is separately the
  compact canonical model string. Do not require native-only fields in provider
  messages; match tool_call_id+content.

Pending permission precedes the durable assistant/tool messages; correlate the
request immediately, then verify assistant.id/source.messageID and its
tool_calls[].id/source.id in final session.history. Plain reject/interrupt do
not require ordinary tool.completed or continuation. Final durable aborted tool
message and fresh provider request carry the prescribed canonical aborted content.


## Amendment v1.0.2 — configured running cancellation evidence

Case16 approval ACK does not imply child launch. Wait for current call's
tool.started.pid AND tool.output stdout READY\n before interrupting.
Configured cancellation emits tool.aborted, not ordinary tool.completed.
Retained subprocess result is tool.aborted.output and correlated durable
tool row output. Require cancelled:true, preserve actual stdout/stderr and
exit/signal/timedOut/truncated facts. Durable row has status:"aborted",
isError:true, structured interruption error and exact canonical content:
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
No ordinary continuation. Keep owned descendant cleanup, no LATE marker and
fresh same-process NEXT_DONE. Do not parse cancellation output from model content.
Supersedes only case16's ambiguous result-encoding wording; trusted no-config
encoding, pipes and all20 calls unchanged. No production workaround required.

Existing restart requirement: case12 explicitly calls session.awaitIdle for
the prior persisted Session11 after restart, requires ok:true/result:null
before admitting its fresh case12 Session/item. Retain reply/timing.
