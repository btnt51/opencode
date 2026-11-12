# M4.07.b public tester brief v1.0.4

FORM01–06: real permission-aware model question→Form→answer, complete six-field DSL,
exact answer projection, public JSONL/HTTP/events, validation and lifecycle. All14
groups in rust-native-form-public-corpus.md and full public types/operations in
rust-native-form-public-contract.md are mandatory. Expected values come from those
documents, never observed output. Root owns HTTP/OS and Original execution.

Own ONLY /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-form/test_form.py.
Plan FIRST and await GO. Author runnable stdlib unittest integration tests; YOU RUN
ONLY AST/static validation. No production/diff/other-test/helper/private capture/DB
read/search/introspection. Approved Agent import/call ONLY from documented
rust-native-jsonl-agent-api.md; do not inspect its implementation. Public operation
details and local provider fixture are in rust-native-form-test-operation.md.

Inputs ROOT_FORM_RUST_BIN/BUN/HOST/PROJECT_DIR/ARTIFACT_DIR are absolute paths.
Launch agent --db FRESH_DB --directory PROJECT_DIR --base-url LOCAL_PROVIDER/v1
--model local-form --bun BUN --host HOST --step-accounting logical
--restart-recovery managed --tool-policy question --max-active-sessions 2
--max-steps 4 --timeout-ms 5000. Add --permission-config ABS_CONFIG only for
permission profiles. Every simultaneous process gets its own DB.

Use asynchronous session.prompt resume:true; one Agent dispatcher and sequential
control calls. Waiting question must have no tool result or second provider request.
Success has exactly two requests and FORM_DONE; fresh marker returns NEXT_DONE.
Dismiss/interrupt have no ordinary continuation; follow-up retains exact canonical
aborted tool content. Match call IDs, output/metadata/history and exact provider content.

READY≤70s, form/permission controls≤2s, ordinary Session replies/settlement≤15s,
natural close/reap≤10s without fallback/errors. Register cleanup before actual start;
close/reap pipes/readers and provider/thread/env/DB independently. Preserve incremental
original-comparison-inputs.json with literal fixtures/expected values before execution,
actual controls/events/history/provider windows/partial outcomes/timing and finalization.
Persist available observations before assertions and in independent finally paths.
Root owns provenance hashes; never read supplied production paths for hashing.

Lists exclude terminal forms; terminal detail remains10min from settlement; restart
returns FORM_NOT_FOUND. Pending does not expire. Interruption cancels its associated
form once; unrelated forms remain. Do not demand detail from a closed process.
Integer validation includes integral numbers outside signed64. Defaults/hidden are
presentation only; inactive answers rejected; unknown answer keys rejected.

Existing --tui-compat none-only guard remains. Interactive question TUI is M6.05,
not accepted here. Do not use permissions as Form entries or collapse dismissal
into an ordinary recoverable result. No external requests, user .env or real keys.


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
