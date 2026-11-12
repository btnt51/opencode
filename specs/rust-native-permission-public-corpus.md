# M4.07.a public operations/corpus v1.0.9

Scope:17 finite flows, genuinely permission-gated native read/write/edit/patch. Parent remains partial through b question/Form and c shell parsing/remaining gates. All paths below are synthetic owned internal fixtures. Do not read user .env/keys. Root drives native HTTP and Original after Native succeeds.

## JSONL operations

Normal {id,ok,result} replies. Request shape {id,sessionID,action,resources:string[],save?:string[],source?:{type:tool,messageID,id},metadata?:object,message?:string}. permission.asked event carries Request, permission.replied carries sessionID/requestID/reply. IDs/time/agent-message identity may differ by runtime and are correlated rather than blindly stripped.

| op | fields | result |
| --- | --- | --- |
| permission.request.list | {} | Request[] |
| session.permission.list | sessionID | Request[] |
| session.permission.get | sessionID,requestID | Request |
| session.permission.reply | sessionID,requestID,decision:once/always/reject,message? | null |
| session.permission.create | sessionID,action,resources,save?,metadata?,source? | {id,effect} |
| permission.saved.list | projectID? | Saved[] |
| permission.saved.remove | savedID | null |

Saved {id,projectID,action,resource,time:{created:number,updated:number}}. Default list namespace is configured/current-location project; explicit projectID filters. There are no global grants. Unknown saved removal idempotent. Missing/wrong-session/stale request PERMISSION_NOT_FOUND. Malformed decision INVALID_REQUEST and pending unchanged. Explicit session.create permissions:Rule[] persist; adoption of existing Session retains first rules.

Without permission config: trusted execution unchanged; pending lists[]; all other above controls and session.create explicitly supplying permissions fail PERMISSION_DISABLED, no storage mutation. HTTP501 {error:{code:"PERMISSION_DISABLED",message:"PERMISSION_DISABLED"}}; JSONL normal failed reply. Configured unsupported policies fail before READY.

## HTTP and events

Normal native serve (without --tui-compat) uses existing Bearer auth and real agent state:
GET /api/permission/request?location[directory]=OWNED_DIR;
GET /api/permission/saved?projectID=ID;
DELETE /api/permission/saved/SAVED_ID;
POST/GET /api/session/S/permission;
GET /api/session/S/permission/R;
POST /api/session/S/permission/R/reply with {decision,message?}.
Location-list {location:{directory,...},data:[...]}; saved/session list/get/create {data:...}; successful reply/remove204. Request404 PermissionNotFoundError; invalid body400; wrong/missing Bearer401. Saved no-query defaults current project, matching the pinned public handler. Existing experimental command/SSE remains available; subscribe/receive connected BEFORE work. Root owns HTTP lifecycle and observations. Original same permission paths with isolated synthetic Basic auth, proper original Session/prompt operations.

Only permission adapters accepted here; preserve text-only TUI guard, no full V2/TUI acceptance. Permission asks are not Form entries.

## Tool gate/error behavior

Read action read, normalized internal resource, save["*"]. Write/edit action edit, target resource/save["*"], preview metadata. Patch prepares all hunks before one edit request with deduplicated source/destination resources, save["*"], preview files/diff. No mutation before approval. Read model denial/correction text Unable to read INPUT; write Unable to write INPUT; patch Unable to apply patch. Error classification PERMISSION_DENIED/PERMISSION_CORRECTED. Plain reject interrupted/aborted, message The user declined this tool call, no ordinary continuation/success. Retain actual wrapped error outputs rather than inventing Source identity for Native codes.

## Finite flows

Each flow records concrete literal fixtures and arguments in manifest BEFORE execution; independent reset before each runtime. Base agent rules start explicit catchall ask, then stated overrides. Root appends Source profile rules after Source default prefixes, uses plural permissions, NEVER blanket session allow that would override ask/deny.

1. Agent allow action ed?t/resource cases/*.txt; write succeeds with no pending. Include nested path to prove wildcard spanning slash.
2. Agent allow then later session exact-target deny; no pending/no mutation, recoverable tool result/continuation.
3. Agent exact deny then later session allow; succeeds, proving session precedence.
4. Read ask→once, no content/tool completion before reply; later read asks again, saved empty.
5. Write ask→plain reject; no mutation/interrupted/no ordinary continuation, fresh NEXT_DONE.
6. Write ask→reject with feedback; no mutation/recoverable wrapped error, PERM_DONE then NEXT_DONE.
7. Two concurrent sessions wait on writes. Always on one saves edit/* exactly once and releases both; subsequent session writes without ask; stale second reply404.
8. That saved grant cannot override exact configured/session deny.
9. Remove saved row; next write asks again. Remove nonexistent ID succeeds.
10. Idle completed execution restart same DB/project retains saved grant AND session rules. Restart with separate configured namespace: old project grant does not authorize it; inspect via public saved-list only.
11. Interrupt waiting read with awaitSettlement:true: pending disappears, stale reply404, no read-result leakage; fresh request works.
12. Close while write waits: natural close joins/removes wait, no late mutation. Pending IDs ephemeral, not grants; do not invent execution-recovery contract.
13. Valid two-target patch asks once containing both resources; neither changes before approval; once applies both.
14. Invalid patch context fails preparation without permission request or changes.
15. One real waiting write plus additional same-session public permission.create; another Session waits too. Reject first Session: both its requests disappear; other Session remains pending. Resolve remaining and prove liveness.
16. Root HTTP real-tool flow: experimental admission→same pending via HTTP/SSE; wrong-session404 and malformed decision400 leave pending; once204 releases actual mutation; final history/bytes match. Missing/wrong bearer401.
17. Edit cases/edit.txt initially old\nkeep\n. First {path:"cases/edit.txt",oldString:"old",newString:"new"}: ask before mutation, once→new\nkeep\n/success/PERM_DONE. Then {path:"cases/edit.txt",oldString:"absent",newString:"unused"}: another ask BEFORE NO_MATCH; once→recoverable NO_MATCH/PERM_DONE/unchanged new\nkeep\n. No saved choice from either once.

Root maps Native explicit project namespaces to two distinct owned Original Git projects using their public IDs. Git metadata lives outside reset child trees. This does not qualify arbitrary placement/routing. Restarts are idle unless specifically close-wait; saved choices/session rules durable, pending ephemeral. Existing plugin permission hooks remain M5.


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
