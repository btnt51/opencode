# M4.07.b public test operation v1.0.4

Only public companion docs and approved Agent transport import/call. Do NOT inspect
Agent implementation, other tests, production, diffs, DB or private artifacts.
Import Agent as documented by rust-native-jsonl-agent-api.md. Root provides absolute
ROOT_FORM_RUST_BIN/BUN/HOST/PROJECT_DIR/ARTIFACT_DIR. Supplied binary/host paths are
launch inputs only; do not read/hash them. Root owns all runtime/provenance/Original.

Author runnable tests in dedicated tests/native-form/test_form.py. Execute only
AST/static checks; Root runs unittest from C/rust/e2e. Keep test plan first.

Launch parameters are in tester brief. OpenAI-compatible loopback SSE fixture uses
HTTP POST /v1/chat/completions; request model local-form, stream:true, normal messages
and question tool. Reply initial delta has role assistant and tool_calls with
index0/id/type:function/function{name:"question",arguments:JSON_STRING}; terminal
chunk finish_reason tool_calls. After matching tool result respond content FORM_DONE,
finish_reason stop. Fresh NEXT marker chosen from newest user input responds NEXT_DONE
and stop regardless of prior tool results. Retain complete requests/responses.
Chunks use id,object:chat.completion.chunk,created1,model and choices/index0/delta;
finish chunk usage prompt_tokens10/completion_tokens5/total_tokens15; data:[DONE].
HTTP response text/event-stream with complete framing and bounded cleanup.

Provider matches behavior by newest user marker and matching toolcall ID; concurrent
Sessions need independent routes. Do not select merely because ANY old tool result
exists. No external endpoints/keys/.env. All links example.invalid remain inert data.

Agent public operations session.create, session.prompt resume:true, session.history,
session.interrupt awaitSettlement:true, close as in API doc. Never concurrently call
Agent.send. Use absolute monotonic deadlines. Case observations capture literal
fields/answers/errors, owned directory snapshot, actual events/history/provider
windows before assertions, and independent finally cleanup.

## Public Session operation signatures for this profile

All calls use Agent.send(OP, **FIELDS), returning the correlated flat reply.

| op | required/optional fields | successful result |
| --- | --- | --- |
| session.create | sessionID; optional permissions:Rule[] | {sessionID} |
| session.prompt | sessionID,itemID,text; optional resume:boolean (default true) | {sessionID,itemID} |
| session.history | sessionID | History |
| session.interrupt | sessionID; optional awaitSettlement:boolean,resume:boolean (both false by default) | {interrupted:boolean} |
| close | none | null |

Use unique nonempty Session/item IDs with ASCII letters/digits/underscore/hyphen,
maximum64 chars. Prompt text is nonempty, maximum65536 UTF-8 bytes. For question
work explicitly pass resume:true; admission reply arrives before model execution
settles, so poll public history/forms. Never block the controller on session.resume.
Session.create is idempotent; retries retain original Session permissions.

History={sessionID,messages:Message[],inbox:[],lastExecution:null|Execution,...}.
Execution includes itemID,status,reason,steps; relevant statuses running,completed,
interrupted,failed. Match itemID before accepting terminal state. Message shapes:

```text
user      {seq,role:"user",content:string,itemID}
assistant {seq,role:"assistant",id?:string,content:string,tool_calls?:ToolCall[]}
tool      {seq,role:"tool",content:string,tool_call_id,name,isError?,output?,metadata?,...}
ToolCall  {id,type:"function",function:{name,arguments:JSON_STRING}}
```

Question success requires the exact output/metadata/isError fields in the Form
contract. A tool-only assistant may have empty content. A stored tool result with
matching tool_call_id enters the next provider request as role tool/content.
After interrupt with awaitSettlement:true, lastExecution is interrupted; earlier
completed history remains. Events carry sessionID/itemID; tool.completed additionally
has callID/name/content and declared tool result fields. Exactly one selected
execution terminal event follows execution.started. For waiter checks, accept only
events in the current prompt's recorded window. Form events have their own declared
form/session correlation and need not have itemID.

Persist original-comparison-inputs.json incrementally: version/profiles/cases/cleanup,
each case ID/reset recipe/public control/tool inputs/independent expected values,
ordered controller trace with replies/errors/timings, available public history and
provider data, close details and terminal snapshots. Root owns HTTP group14,
credential/SSE setup, OS observations and Source comparator. Tool-call/history IDs
are opaque and correlated, never blindly stripped. Retain profiles and captures;
remove temporary DB only after required restart checks. Pending forms are ephemeral.


Amendment v1.0.2 (same FORM01–06/14groups): group02 content exactly:
```text
User has answered your questions: "Choose color"="Unanswered", "Choose features"="Unanswered". You can now continue with the user's answers in mind.
```
Execution-time gate rejection (not group04 whole-tool deny) uses this compact JSON STRING:
```json
{"error":{"type":"permission.rejected","message":"Permission denied: question"},"content":[]}
```
Interruption of a waiting question retains canonical durable/future content:
```json
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
```
Native structured codes/status remain separate. Permission events are the documented
permission.asked and permission.replied; no permission.rejected event is required.
Match current call identity, preserve no-form/noordinarycontinuation/lifecycle checks.
No ownership or scope change.


## Amendment v1.0.3 — configured whole-tool deny (FORM01/03/06, group04)

For the question profile, evaluate agent rules followed by Session rules on each
model request. Take the last rule whose action matches question. If its resource
is literal "*" and effect deny, omit question from advertised tools. Saved grants
do not restore availability. Other tool policies and M4.07.a gates are unchanged.

A provider that nevertheless calls the hidden question receives this recoverable,
correlated result; it does not enter permission or Form waiting:

```json
{
  "isError": true,
  "output": {
    "type": "error",
    "code": "TOOL_UNAVAILABLE",
    "message": "No tool named \"question\" is currently available. Please use a tool from the available tool list."
  },
  "content": "{\"error\":{\"type\":\"tool.execution\",\"message\":\"No tool named \\\"question\\\" is currently available. Please use a tool from the available tool list.\"},\"content\":[]}"
}
```

Persist/project the exact compact content string, including in the second provider
request. Ordinary continuation completes FORM_DONE. A fresh same-Session request
returns NEXT_DONE and retains the earlier tool payload. No form, permission request
or saved choice is created. Ask profiles continue to advertise question and require
permission→once→Form. Actual execution-time rejection remains permission.rejected;
that is not the whole-action deny oracle. Compare actual advertising, forced-call
recovery and future model content on Original. All14 groups and ownership remain.


## Test-operation clarification v1.0.4 (FORM01–06 unchanged)

Ordinary Session replies (create/prompt/history) have a15s limit. Form/permission
controls retain strict2s. Settlement polling uses one absolute15s deadline from the
relevant admission/decision acknowledgment; each history request receives that
remaining deadline, without a separate2s cap. Nonterminal replies may be polled
again within the same budget. Never restart the15s window after a running reply.
Persist each reply before further polling; preserve available failure/partial data.
Running is neither terminal success nor failure. No production change follows from
this operation correction. Run affected group04, then full required Form suite;
permission control timeouts remain separate unresolved checks. No new group/scope.
