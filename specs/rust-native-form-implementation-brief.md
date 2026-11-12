# M4.07.b implementation brief v1.0.4

FORM01–06: genuine Rust Form service and registered question tool, distinct from
Permission. Parent remains partial until c. C=/home/btnt51/ai/opencode/rust/target/continuation-worktree,
HEAD2b09d17ce9. B=/home/btnt51/ai/opencode/rust/target/v2-baseline pinned3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Read B core/src/form.ts,tool/plugin/question.ts and protocol/groups/form.ts,
server/handlers/form.ts for narrow technical context. Public contracts/corpus are companions.

FORM01: logical --tool-policy question advertises only question; supports optional
existing permission config. Before question form creation, authorize action question,
resources["*"], source tool identity, NO save patterns. Permission/form waits are
distinct. No config preserves trusted execution; generic forms are independent of it.

FORM02: Rust owns six-field DSL, definition/answer validation, conditional activation,
ownership, pending/terminal state and waiters. No SQLite forms/grants alias. Lists
are pending-only; terminal lookup lasts ten minutes from settlement, without public
timestamps; restart removes all forms. Pending has no TTL. Defaults/hidden do not
insert answers. Number uses finite binary64 semantics; integer is mathematical
integrality, not signed64 capacity. UTF-16/JS regexp/date semantics must match.

FORM03: question conversion, canonical content/output/metadata and malformed-input
handling follow public contract exactly. Success output={answers:string[][]},
metadata={answers:string[][]}, isError:false. Correlate event/history/provider/call ID;
provider contains content rather than event-only metadata. Dismissal interrupts,
no ordinary completion/continuation; later history carries canonical aborted content.

FORM04: JSONL and normal-serve HTTP/SSE use real forms. Auth before ownership lookup;
known-session checks preserved. Keep existing --tui-compat none-only guard. Interactive
question TUI consumption remains M6.05; coding-TUI acceptance is excluded here.

FORM05: invalid answers leave pending; settlement has one winner. Cancel/interrupt/
close release associated waiters; one cancellation transition; unrelated forms and
Sessions remain independent. Do not require a response from a closed process.

FORM06: all14 groups, Native first then identical Original operations/independent reset,
bounded cleanup, filesystem immutability and same-process follow-up. Root runs apps,
Original/HTTP/OS, fmt/clippy/Cargo, canonical Bun and affected permission/TUI checks.

Authorized production writes ONLY rust/cli/src/agent.rs,agent/logical.rs,
agent/execution.rs,agent/permission.rs,NEWagent/form.rs,serve.rs,tui_api.rs;
rust/bridge-host/main.ts and NEWform-validation.ts. A narrow op form.scalar may return
{length,pattern:null|match|mismatch|invalid,email,uri,date,dateTime} for
{text,pattern?}, using JS primitives. No TS Form state/question executor; no Core
imports or new deps assumed. Ask before essential extra paths. Public Protocol/
HttpApi changes require settled ownership and generated client regeneration.

Tester owns only rust/e2e/tests/native-form/test_form.py; no tests/brief/settings edits
by implementer. Other workers are present: preserve their work and protected fixtures.
Exclude broad plugin/config discovery, MCP elicitation, sandbox M4.08 and full placement.


Schema precision v1.0.1: question option description is retained exactly alongside
value/label: {value:"Blue",label:"Blue",description:"Cool"}. Optional form metadata
is an object with string keys/arbitrary JSON values (nested arrays/objects/null
allowed); top-level arrays/scalars/null invalid. Omitted metadata stays omitted.


Group03 Native error envelope v1.0.1: this is a recoverable tool result, not a
controller failure. tool.completed and corresponding durable tool message expose
isError:true, output:{type:"error",code:"INVALID_ARGUMENTS",message:"Invalid question arguments"},
content:"Invalid question arguments". Provider tool content is that exact text.
Read classification at output.code, not content. Preserve no-form/recovery/fresh
NEXT checks; Original malformed-argument comparison remains rejection-class-only.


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
