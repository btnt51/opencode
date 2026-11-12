# M4.07.a public test operation v1.0.9

Author runnable black-box Python unittest; tester executes ONLY AST/static checks. Root runs applications and Original. Never replace runtime tests with static case-ID assertions. Read only public briefs/fixtures and the documented approved Agent API. Normal import/call Agent is allowed, not opening/searching/introspecting its source. No supplied production-file reads even for hashing.

Inputs ROOT_PERMISSION_RUST_BIN,ROOT_PERMISSION_BUN,ROOT_PERMISSION_HOST,ROOT_PERMISSION_PROJECT_DIR,ROOT_PERMISSION_ARTIFACT_DIR are absolute. Profile files and immutable fixture scripts go under artifact directory, outside reset project. Databases remain through deliberate restart flows, then explicit close/cleanup. Root may supply project namespace strings or tester records stable synthetic namespaces in manifest for Root mapping.

Agent argv:
RUST_BIN agent --db FRESH_ABS_DB --directory PROJECT_DIR --base-url http://127.0.0.1:PORT/v1 --model local-permission --bun BUN --host HOST --step-accounting logical --restart-recovery managed --tool-policy read|write|patch|none --permission-config ABS_CONFIG --max-steps 4 --timeout-ms 5000.
Patch model gpt-native-patch instead. Config JSON {projectID:"owned-a",agentRules:[{action:"*",resource:"*",effect:"ask"},...overrides]}. Omit permission flag for disabled/trusted control. Source counterpart uses matching model/profile rules, explicit Session rules, no blanket Session allow.

Use ONE reusable provider process and pooled Agents where profile permits; distinct fresh DB for each concurrent Agent. Reuse closed DB only for explicit restart flows. Register ownership on ACTUAL Agent before start; natural close must return reply.ok/exit0≤10s, no fallback/errors, reaped/readers/stdin/stdout closed. Independently close provider/socket/thread, restore env, remove owned temporary resources, persist cleanup after callbacks. Source comparison needs persistent project/profile/scripts; do not delete them early.

Provider fixture is standard local ThreadingHTTPServer on127.0.0.1:0, POST /v1/chat/completions JSON {model,messages,tools,...}. Record actual requests. Select behavior by newest user text BEFORE retained old tool history. Each run selects its exact declared read/write/edit/patch call, arguments encoded JSONstring and unique call-ID. Matching role-tool continuation returns PERM_DONE; fresh continuation user text returns NEXT_DONE. Plain reject/interrupt must NOT produce an ordinary second provider request for that execution. Counts and callID/content linkage are asserted per request window, not reused cached successes.

SSE HTTP200 Content-Type:text/event-stream; each record `data: JSON\n\n`, final `data: [DONE]\n\n`. Common chunk fields {id:"fixture",object:"chat.completion.chunk",created:1,model:MODEL}. First choices[{index:0,delta:{role:"assistant",tool_calls:[{index:0,id:CALL_ID,type:"function",function:{name:TOOL,arguments:JSON_STRING}}]},finish_reason:null}]. Second choices[{index:0,delta:{},finish_reason:"tool_calls"}],usage{prompt_tokens:10,completion_tokens:5,total_tokens:15}. Text: first delta{role:"assistant",content:"PERM_DONE" or "NEXT_DONE"}; second finish_reason:"stop", same common/usage fields. No real API keys/dotenv/external models.

Start work with session.prompt resume:true, which returns durable admission before asynchronous execution settles. Poll documented Agent.events and permission list/get while work waits; do not block controller with session.resume or concurrently invoke Agent.send. Matching Session/item/event window prevents stale events from satisfying a new case. Each controller op absolute monotonic deadline≤2s; after action await matching terminal/history≤15s. No busy-loop unbounded sleeps.

Persist incremental original-comparison-inputs.json with resources/profiles/cases/cleanup. A case declares literal initial UTF8 file map/directories, reset root, exact control/tool arguments, rules/project/session and independently expected effect/files. Actual capture includes before/after ALL relative paths/types/hex bytes/SHA (including unexpected children), public pending requests/events/replies/history/provider window/timings. Capture structured completions independently of successful resume/control replies. Guard captures independently, mark unavailable data, preserve original failure, save before assertions/finally. Root repeats independent reset before Source; no observed value substitutes for an expectation.

Root owns native HTTP/OS validation and Original API operator. Public control envelopes/status/routes remain exactly those in corpus. No new IPC framework or extra helper sources are needed.

Concurrent profiles in flows7/15 explicitly include --max-active-sessions 2; never presume two active sessions under the default capacity. Patch wire args use patchText. Keep operations as a phase-keyed object containing ordered traces, and verify event/history/provider tool content equality.


Amendment v1.0.4 (same17 flows): flow14 PREPARATION_FAILED is a recoverable tool error. Require execution completed, exactly two provider requests and final PERM_DONE, correlated error tool content equal across completion event, durable history and provider continuation, no permission request and unchanged bytes. Do not expect execution.failed or a one-request terminal failure.

Timing v1.0.4: permission controller operations (list/get/reply and other permission controls) retain a2s deadline. Ordinary session.create/session.prompt/session.history replies use15s; execution settlement after decision15s, READY70s, natural close/reap10s. Record actual timings/outcomes. Do not apply controller2s to all session operations. Earlier failed runs remain unchanged.


Amendment v1.0.5 — supersedes prior bare/wrapped error-content expectations. For permission-enabled profiles, exact model-visible error content is a compact JSON STRING with error before content, type before message. Native error codes remain separate. The correlated tool.completed.content, durable tool-message content and provider continuation content MUST equal:

Flow02 configured deny:
```json
{"error":{"type":"permission.rejected","message":"Permission denied: edit"},"content":[]}
```

Flow06 feedback reject:
```json
{"error":{"type":"tool.execution","message":"Unable to write cases/write.txt"},"content":[]}
```

Flow14 PREPARATION_FAILED:
```json
{"error":{"type":"tool.execution","message":"patch verification failed: Failed to find expected lines in cases/a.txt:\nmissing"},"content":[]}
```

Flow17 second edit NO_MATCH:
```json
{"error":{"type":"tool.execution","message":"Could not find oldString in cases/edit.txt. It must match exactly, including whitespace and indentation."},"content":[]}
```

All four are recoverable: exactly two provider requests and completed PERM_DONE. Keep all17 flows, timing split v1.0.4, before-decision mutation prohibition, cleanup and identity/content correlation. Flow14 remains no ask/no mutation. Flow17 second edit must ask before NO_MATCH; once leaves new\nkeep\n and saves nothing. Plain reject remains interrupted/aborted with no ordinary continuation. Do not replace detailed preparation/NO_MATCH messages with generic leaf wrappers. Trusted opt-out profiles keep their accepted behavior.


Amendment v1.0.6 — preserve existing HTTP session validation on GET /api/session/{sessionID}/permission, including --tui-compat/none. Authenticate first: missing/wrong auth401. Unknown Session returns404 using existing session-not-found response. Known Session with disabled permission profile returns200 empty list; with enabled profile returns its pending requests. Other PERMISSION_DISABLED controls, TUI guard,17flows and production ownership stay unchanged. Root runs focused existing route regression and affected TUI checks; no new tester source required for already-covered behavior.


Amendment v1.0.7 — existing flow05 plain reject keeps interruption, unchanged bytes, empty pending, no ordinary tool.completed or provider continuation. For permission-enabled profiles, the durable aborted tool model content included in the next NEXT request MUST equal this compact JSON STRING:
```json
{"error":{"type":"aborted","message":"The user declined this tool call"},"content":[]}
```
Require exact matching rejected call ID and final NEXT_DONE. Preserve execution interruption and Native structured classification independently. Aborted semantics do not require a status field literally named aborted across different public APIs. Trusted opt-out unchanged. This extends the existing flow05 future-request assertion; all17 flows, nine production write paths, deadlines and cleanup remain unchanged.


Amendment v1.0.8 — restore existing flow06 follow-up coverage: after feedback recoverable result and PERM_DONE, submit P06NEXT in the same Session and agent process; require NEXT_DONE. Its provider request must retain exactly one correlated call-p06 tool message with compact JSON content:
```json
{"error":{"type":"tool.execution","message":"Unable to write cases/write.txt"},"content":[]}
```
Keep bytes unchanged, no new pending request and no saved choice. Persist the follow-up observations before assertions. This completes an existing requirement, not an added flow;17 flows, ownership and deadlines unchanged. No production change expected.


Amendment v1.0.9 — existing flow11 permission-enabled interrupted call-p11a durable model content and its projection in the fresh P11B provider request must equal this compact JSON STRING:
```json
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
```
Preserve Native interruption codes, execution status and control messages separately. Require no ordinary continuation, no leaked read bytes, pending cleanup and stale-reply404. Extend the existing P11B assertion with this exact correlated previous-tool payload; P11B still asks again, succeeds after once and preserves bytes. Trusted opt-out,17 flows, nine production paths, deadlines and cleanup unchanged.
