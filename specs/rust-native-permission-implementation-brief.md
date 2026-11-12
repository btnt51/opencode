# M4.07.a implementation brief v1.0.9

PERM01–06: Rust permission decisions genuinely gate native read/write/edit/patch, with pending/reply APIs and project-scoped saved choices. Parent M4.07 remains PARTIAL: b question/Form, then c parsed-shell resources and remaining native coverage. Do not jump to M4.08 or claim complete permission/plugin/TUI support.

PERM01 opt-in logical `--permission-config ABS_JSON` containing {projectID:string,agentRules:Rule[]}. Configured read/write/patch/none supported; shell/search/auto/other profiles fail closed before READY pending c. Session.create optionally persists permissions:Rule[]. Omitted flag preserves trusted execution; pending lists return[]; saved-list/get/create/reply/remove and session.create supplying permissions fail PERMISSION_DISABLED without storage mutation. JSONL normal error; HTTP501 {error:{code:PERMISSION_DISABLED,message:PERMISSION_DISABLED}}. Explicit project namespace is not placement/discovery.

PERM02 ordered rules; session appends agent; last matching wins. Wildcards normalize backslashes, match whole strings, support*/? and source command trailing-space-wildcard behavior. Unmatched ask. Effective configured denies checked BEFORE saved allows; any denied resource denies. Otherwise saved project allows may resolve asks. Permission evaluation plugin hooks remain M5.

PERM03 validate/prepare WITHOUT mutation, await permission, then commit. Read action read; write/edit/patch edit with resource(s), save["*"], source tool identity, preview metadata. Patch prepares all hunks first. Shared mutation locks span preparation/decision/commit; no DB/control locks held while waiting. Edit valid target with absent oldString STILL asks before returning NO_MATCH; preserve earlier identical/empty oldString validation. Unsupported external placement/resource cases fail closed pending c/M3/M7.

PERM04 once releases one request. Always durably saves/deduplicates project/action/save tuples and reevaluates other pending across sessions; configured deny wins. Reject without feedback aborts execution/no ordinary continuation, preserving an aborted tool state; message The user declined this tool call. Reject with feedback is recoverable through original leaf error wrapping. Reject cascades other pending in SAME session only.

PERM05 interrupt removes owned waits; stale/wrong-session reply fails. Close joins cleanup before ack. Saved choices/session rules persist; pending ephemeral. Add compatible tables to existing SQLite, never reset storage. Saved-list defaults configured/current-location project; explicit projectID filters. Authorization always uses request project, not inspected saved-row namespace.

PERM06 JSONL operations and real normal-serve HTTP permission routes/events in public annex; replace permission placeholders. Preserve --tui-compat none-policy guard. Question/Form is DISTINCT service, never fabricate forms for permission asks.

Production ownership ONLY rust/cli/src/agent.rs,agent/execution.rs,agent/logical.rs,agent/read.rs,agent/write.rs,agent/patch.rs,NEWagent/permission.rs,serve.rs,tui_api.rs. No bridge/Protocol/HttpApi/generated-client/dependency changes expected. C=/home/btnt51/ai/opencode/rust/target/continuation-worktree HEAD5ace3f3766. B=/home/btnt51/ai/opencode/rust/target/v2-baseline immutable3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; core permission.ts,permission/{saved,sql}.ts, file-access.ts/tool leaves and server permission handler.

Full finite17 flows in public annex; native first→same Original→affected trusted/HTTP regressions→Cargo/Bun/review/commit. Tester owns ONLY rust/e2e/tests/native-permission/test_permission.py, authors runnable tests but only AST executes; root owns apps/original/HTTP observations/evidence/docs/Git. Other workers present; preserve edits/protected unrelated fixtures, never edit tests/briefs/settings. Ask before essential extra write paths.


PERM06 clarification v1.0.3 (same17 flows): flows7/15 use --max-active-sessions 2 on their shared agent; other profiles may also use2. Patch input is {patchText:COMPLETE_PATCH}; flow14 specifically PREPARATION_FAILED/no ask/no mutation, not arbitrary failure. Manifest operations is a phase-keyed object with ordered actual traces, never a list merged as an object. Assert exact tool content equality across correlated completion event, durable history and provider continuation, without accepting missing values. Plain rejection intentionally has no ordinary completion/continuation.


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
