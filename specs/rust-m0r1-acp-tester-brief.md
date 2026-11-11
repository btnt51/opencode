# TESTER BRIEF v1.0.5 — M0.16: finite ACP reference

Plan first. Own only `tests/cli-acp/test_acp.py`; no production/helper source or private artifacts.

Use source-runtime and M0.11 public TestMcpList composition. Module-only import; cleanup before `setUp`; bootstrap fresh Path without mkdir; configure/install once. Persist separate source-status/version results before assertions. Do not start a managed service.

Write global ROOTH provider config from `specs/fixtures/rust-m0r1-root-tui-h/provider-contract.md`; use **registration/SSE sections only**. ACP has no exposed HTTP URL/password: do not inspect private credentials/state. Readiness/model proof comes through ACP.

Use narrow Popen stdin/stdout pipes, separate stderr and bounded JSONL reader. Stdout must contain JSON-RPC2.0 objects, one per LF. Requests have unique numeric IDs:

```json
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":1,"clientInfo":{"name":"owned-acp-client","version":"1"},"clientCapabilities":{}}}
```

Response: same ID, `result` or `error`. Initialize result requires protocolVersion1, agentInfo name OpenCode/version local, loadSession true, prompt embeddedContext/image true, MCP http true/sse false, session close capability `{}`; extra fields allowed.

Send:

```json
{"jsonrpc":"2.0","id":2,"method":"session/new","params":{"cwd":"ABS_BOOTSTRAP","mcpServers":[]}}
```

Result contains opaque `sessionId:S`, `configOptions`; model select option currentValue `rooth/local`, mode rooth. Exact optional fields await capture.

**Lifecycle A**

1. `session/prompt`, `{sessionId:S,prompt:[{type:"text",text:"ACP_SUCCESS_INPUT"}]}`. Provider promptly streams `ACP_SUCCESS_FIRST ACP_SUCCESS_LAST`.
2. Start another prompt, text `ACP_CANCEL_INPUT`; provider flushes FIRST and holds. While response pending, send notification without ID:
   `{"jsonrpc":"2.0","method":"session/cancel","params":{"sessionId":"S"}}`.
   Expected prompt result stopReason `cancelled`; settle partial details by capture. Release fixture only after response.
3. Prompt `ACP_AFTER_CANCEL_INPUT`; require successful answer/session reuse.
4. Request `session/list`, `{cwd:BOOTSTRAP}`; `result.sessions` includes S. Request `session/load`, `{cwd:BOOTSTRAP,sessionId:S,mcpServers:[]}`; replay notifications prove prior known user/assistant content, with no provider request.
5. Request `session/close`, `{sessionId:S}`, expected result `{}`; close stdin, keep draining stdout/stderr through EOF. Expected exit0 within10s.

Successful prompt result stopReason `end_turn`. Text notifications:

```json
{"jsonrpc":"2.0","method":"session/update","params":{"sessionId":"S","update":{"sessionUpdate":"agent_message_chunk","messageId":"OPAQUE","content":{"type":"text","text":"CHUNK"}}}}
```

Concatenate text per prompt; allow other valid notifications. Load also emits `user_message_chunk`.

**Lifecycle B**

Fresh `P acp`, initialize/new, prompt `ACP_DISCONNECT_INPUT`. After provider FIRST flush while request pending, close client stdin and stdout pipe ends without cancel/session-close. Retain stderr and actual process outcome. Exact exit/partial oracle is capture-pending; do not substitute killing the process except recorded fallback.

Expected total provider requests four; no external routes. Root witnesses ACP/private-child termination. Startup/prompt90s, cancel15s, close10s, fallback2s each. Originals private/hash-bound; no system/request-body disclosure.

Root captures before final writer GO, then runs exactly one stdlib unittest/checks/audit/review. No unresolved branch may be silently skipped.

## v1.0.1 — setup amendment

Before launching each `P acp`:

- Create an owned UTF-8 `models.json` containing exactly `{}\n`.
- Set child environment `OPENCODE_MODELS_PATH` to its absolute path.
- Retain `OPENCODE_DISABLE_MODELS_FETCH=1`, clean runtime environment and declared localhost ROOTH global configuration.
- Record configuration/catalog hashes and require their bytes unchanged afterward.

After initialize/new-session, **before sending any `session/prompt`**, require:

- Model config option: `id:"model"`, `type:"select"`, `category:"model"`, `currentValue:"rooth/local"`; selectable options include `rooth/local`.
- Mode config option: `id:"mode"`, `type:"select"`, `currentValue:"rooth"`; selectable options include `rooth`.
- Local fixture request count remains zero.

If either selection is wrong, absent or setup errors, retain evidence and stop setup without submitting a prompt, retrying prompts or using another model. Do not discover private standalone HTTP credentials.

Preserve R1 as a setup failure: two prompts were submitted under the wrong catalog and the owned fixture received zero requests. It supplies no valid local-provider prompt qualification.

The two lifecycles and remaining contract are unchanged.

## v1.0.2 — captured public oracles

R2 establishes local-provider capture facts, not independent acceptance. Final test writing may proceed.

Setup/counts: before lifecycle A’s first prompt, fixture count is0; before lifecycle B’s first prompt, it is3. Initialize/new-session must leave those counts unchanged. Both sessions select model `rooth/local`, mode `rooth`; effort, when present, is `default`. Four provider requests total, in order: SUCCESS, CANCEL, AFTER_CANCEL, DISCONNECT.

Prompt responses:

- SUCCESS and AFTER_CANCEL: `stopReason:"end_turn"`, usage `{"inputTokens":10,"outputTokens":4,"totalTokens":14}`, `_meta:{}`.
- CANCEL: `stopReason:"cancelled"`, `_meta:{}`, no usage.
- Session close: result `{}`.
- Successful responses have matching request IDs and no JSON-RPC error.

Concatenated agent text is exactly:

- `ACP_SUCCESS_FIRST ACP_SUCCESS_LAST`
- `ACP_CANCEL_FIRST ` — trailing space retained.
- `ACP_AFTER_CANCEL_FIRST ACP_AFTER_CANCEL_LAST`

Capture emitted one combined text chunk for each. Preserve actual chunk records; concatenation does not impose a chunk-count requirement.

Scope replay collection to `session/load`. It must replay the three known user/assistant pairs in order, preserving assistant message IDs observed during prompts. Load/list cause no provider requests. Extra valid metadata notifications remain allowed.

A: after session-close result, stdin EOF yields exit0, empty stderr, no fallback. B: close client pipe ends while DISCONNECT prompt is held. ACP exits0 with empty stderr/no fallback; no prompt response is required after stdout is deliberately closed. Coordinator verifies owned private-server children terminate; no credential/HTTP endpoint discovery.

Use a bounded reader and close owned Popen stream objects exactly once. Do not raw-close descriptors still owned by those objects. Preserve harness closure warnings separately from ACP stderr; do not attribute capture-harness warnings to the application.

All original model isolation, lifecycle bounds, privacy, cleanup and review requirements remain unchanged.

## v1.0.3 — public operation contract

Two lifecycles/four requests unchanged; own only test_acp.py, helpers unchanged. No production change, extra scenario or general framework. Complete affected static review before runtime.

```python
import test_mcp_list
inner = test_mcp_list.TestMcpList("test_three_profiles")
self.addCleanup(lambda: self.assertTrue(inner.doCleanups()))
inner.setUp()
inner.profile_roots = {"empty": inner.root / "project"}
inner.bootstrap = inner.profile_roots["empty"]
inner._configure_environment()
inner._install_runtime()
```

Do not pre-create bootstrap. Complete source-preflight argv comes from parent `ROOT_TUI_SOURCE_PREFLIGHT_COMMAND_JSON`; P from `ROOT_TUI_COMMAND_JSON`. Do not invent input names or prepend P to preflight argv.

Preserve inherited evidence including `profiles.empty.cwd`; add `acp`. Save every result before assertions/next operation. Helper keys: `process_started,exit,stdout,stderr,timed_out,reaped,signal,elapsed_seconds,completed_monotonic,completed_at_utc`; determine stderr emptiness from captured stderr.

For each ACP launch persist PID/argv/cwd/start facts and register cleanup **before waiting**. Coordinator alone observes descendants. Retain raw sends/receives/stderr, partial failures and lifecycle outcomes privately/hash-bound.

Provider accepts only POST `/v1/chat/completions`; record method/path/body hash/milestones. Full bodies go to separate private files. Classify the **current last user input**, never an earlier history marker. Success SSE emits separate FIRST/LAST events, then stop/usage/DONE; do not substitute one combined event.

CANCEL/DISCONNECT barrier: provider FIRST flushed **and prompt response still pending**. Do not wait for ACP text/complete answer. Release CANCEL only after cancelled response; release DISCONNECT only after ACP closes. Held handlers close without LAST/finish/DONE; timeout is failure, not automatic successful completion. Counts0 before A,3 before B,4 total.

Retain correlated responses and valid notifications; check declared results/error absence. Concatenate answer fragments per message ID without chunk-count assertions. Load replay verifies **interleaved ordered pairs** SUCCESS user/assistant, CANCEL user/partial assistant, AFTER_CANCEL user/assistant; separate unordered lists are insufficient. Preserve assistant IDs. Local model/mode gates remain before each lifecycle’s first prompt; wrong selection fails without prompting.

Graceful EOF and abrupt pipe-close use10s from their respective actions. Record/reject timeout even if expected exit arrives later. Coordinate bounded readers/owned stream-object closure; no duplicate raw-FD close. Retain actual stdout/stderr through final drain. Both ACP exits0/empty stderr/no fallback; harness warnings recorded separately.

Every failure attempts bounded process/reader/provider cleanup. Record terminate/kill attempts, reap state, listener/handler termination and partial streams. Cleanup errors must remain visible without erasing original failure. Existing privacy/oracles unchanged.

## v1.0.4 — targeted harness correctness

The contract remains unchanged. These are harness initialization, ordering and deadline-accounting issues; no ACP application failure has been observed. Apply targeted owned-test fixes only; no rewrite/framework/scenario change. Complete affected static validation before runtime.

- Initialize evidence-recording facilities before the first protocol write/read. If recording fails, preserve the original failure and available cleanup outcomes.
- After releasing a held provider handler, wait boundedly for actual completion before asserting completion milestones. Release alone does not prove completion.
- Record intentional client pipe closure independently from how the reader stops. Natural EOF and an expected owned-close condition are both valid; do not require a particular exception/sentinel. Unexpected read errors fail.
- Record the first pipe-closure timestamp **before invoking it**. Existing10s lifecycle bound starts there, not after closure actions finish.
- Collect replay notifications through load completion, then concatenate all fragments per message ID in first-seen order. Compare six complete user/assistant blocks afterward; do not reject an intermediate fragment because the last block is incomplete.

All response/model-isolation/count/privacy/cleanup assertions remain strict. Two lifecycles/four provider requests unchanged.

## v1.0.5 — exceptional cleanup clarification

ACP06 requires independent, bounded cleanup stages. If an earlier stage fails, continue attempting remaining applicable actions: provider release, process termination/kill/reap, reader joins and owned stream closure. Retain every cleanup error and actual outcome alongside the original failure; do not mask it or report unattempted actions as completed.

Existing requirement only: two lifecycles/four requests unchanged, no fault-injection case or framework. Apply targeted owned-test correction/static check, then root repeats the same full profile as R2.
