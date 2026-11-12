# M4.07.a public tester brief v1.0.9

PERM01–06,17 finite flows in rust-native-permission-public-corpus.md. Own ONLY /home/btnt51/ai/opencode/rust/target/continuation-worktree/rust/e2e/tests/native-permission/test_permission.py. Plan FIRST, await GO. AUTHOR RUNNABLE Agent integration tests; YOU EXECUTE ONLY AST/static validation. Root executes apps/original. Static case-ID assertions are insufficient. No production/source/helper/other-test/diff/private capture/DB inspection.

Approved normal IMPORT/CALL ONLY Agent from documented rust-native-jsonl-agent-api.md; do not open/search/introspect its implementation. Public companion rust-native-jsonl-test-operation.md, rust-m2a-public-contract.md02/04/07, rust-m3c-public-contract.md03/04. Full local fixture/CLI details in rust-native-permission-test-operation.md. Root inputs ROOT_PERMISSION_RUST_BIN/BUN/HOST/PROJECT_DIR/ARTIFACT_DIR. Never read supplied production paths for hashing; root owns provenance.

Config {projectID:string,agentRules:[{action,resource,effect:allow|deny|ask}]}. Optional session.create permissions:Rule[] persist. Rules append session after agent; last match wins. Wildcards*/?, whole strings/backslash normalization. Configured deny precedes saved allow. Once not saved; always saves project patterns and may release other pending sessions. Reject cascades its session only. Read action read; mutations action edit. Pending request includes identity/action/resources/save/source/optional preview metadata; no bytes may change before decision. Edit NO_MATCH still asks first after validating target.

Use async session.prompt resume:true to start work, poll documented events/pending while controls remain responsive. Never block controller behind session.resume or concurrently call Agent.send. Provider returns exact assigned toolcall, then matching tool result→PERM_DONE; plain reject/interrupt has no ordinary second request. Fresh NEXT_DONE proves same-process/session liveness. Ordinary deny/feedback has native PERMISSION_DENIED/PERMISSION_CORRECTED and source-compatible wrapped model content; plain reject is interrupted/aborted, not success/ordinary error continuation. Aborted records are allowed; no leaked successful result.

Native supported configured policies read/write/patch/none; unsupported policies fail before READY. Models local-permission for read/write, gpt-native-patch for patch. No config preserves trusted execution: pending lists[], other controls PERMISSION_DISABLED; explicit session rules fail before session creation. HTTP501 error shape in annex, no storage changes.

Save incremental original-comparison-inputs.json: version/resources/profiles/project namespaces/cases/cleanup. Each case literal control/tool args/rules/resetRecipe independently expected bytes/decisions vs actual replies/events/pending/history/provider windows/before-after snapshots. Entire owned project scope includes unexpected files, relative types/hex bytes/hash. No DB inspection; hashes only YOUR fixtures/config/scripts. Persist observations BEFORE assertions and independently in failure/finalization; completion capture independent of resume success. Root restores recipes before Original. Keep persistent fixtures/configs for root; remove temporary DB only after required restart flows/root comparison no longer needs it.

Controller list/reply≤2s; settlement≤15s after action; READY≤70s; actual Agent.close≤10s. Register cleanup for each ACTUAL Agent before start, explicitly close/reap/pipes/readers with no fallback/errors, independent provider/thread/env/DB cleanup and final manifest after callbacks. Missing observations marked unavailable, original failure preserved. No EOF/disappearance acceptance.

Root owns HTTP/OS observations and original project mapping, full checks/review. Pending lifecycle and saved/session restart tested through public operations. Question/Form b, shell/search/external c, sandbox M4.08, plugin hooks M5 and full placement/API/TUI remain open.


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
