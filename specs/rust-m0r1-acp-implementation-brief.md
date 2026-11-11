# IMPLEMENTATION BRIEF v1.0.5 — M0.16: finite ACP reference

**Requirements:** ACP01 handshake/session; ACP02 prompt/stream/history; ACP03 cancellation/reuse; ACP04 graceful close; ACP05 abrupt client disconnect; ACP06 evidence/cleanup.

**Finite scope:** Two sequential `P acp` processes in one owned fixture. First: initialize/new session, successful prompt, held prompt/cancel, successful reuse, public history replay, session close and stdin EOF. Second: initialize/new session, held prompt, abrupt closure of client pipe ends. No production changes/models outside localhost.

**Technical context:** ACP owns a private standalone server with an internal lease credential. Do not discover it through environment/private storage or assume a managed endpoint. Public state proofs use ACP new/list/load notifications. Coordinator separately observes owned process generations and cleanup.

Reuse ROOTH registration/SSE configuration, not its HTTP catalog-preflight procedure. ACP new-session configuration options establish selected local model/agent. Global provider config precedes launch; bootstrap empty-MCP config remains unchanged.

**Ownership:** Tester owns only `C/rust/e2e/tests/cli-acp/test_acp.py`, including narrow JSONL/provider orchestration. Frozen TestMcpList/runtime unchanged. Root owns initial capture/scripts/publication/docs/OS/Git.

**Provider:** Accepted localhost OpenAI-compatible SSE. Success emits case FIRST/LAST, stop/usage/DONE promptly. Cancellation/disconnect responses flush FIRST and hold; after release close without emitting LAST. Expected requests: three first-lifecycle prompts plus one second-lifecycle prompt; capture confirms counts.

**Capture gate:** Root captures exact initialize/new/config-option schemas, text notifications, success/cancel results, replay content, stderr/exits and both close outcomes. Graceful EOF source behavior exits0; abrupt active pipe closure and terminal partial details remain capture-pending. No dependent final assertions before paired addendum. Preserve failures honestly.

**Acceptance:** Correlated JSON-RPC responses; real provider-backed answers; cancellation settles pending prompt and session remains usable; load replays known history without provider calls; graceful close/EOF and abrupt disconnect terminate owned ACP/private-server generations within declared bounds. No HTTP credential discovery or private DB assertions.

**Checks/bounds:** Plan first; one focused unittest/two lifecycles, AST/diff, canonical Bun check, OS cleanup audit/final review. Startup/new/prompt90s, cancel response15s, close/EOF/disconnect10s; fallback waits2s each, all fixture workers bounded. Retain originals/partial failures before assertions, privately/hash-bound; publish recursive sanitized projections.

**Accounting/exclusions:** Zero local parameter cells. Globals remain separately owned; handler acceptance would802/167,969 IDs, whole-command acceptance0. Exclude alternate cancel mechanisms, provider auth, filesystem/tools, full ACP lifecycle/platform/native parity. RUN09 unchanged.

## v1.0.1 — setup amendment

Source supports the existing ACP fixture’s empty-model-catalog mechanism: a valid owned catalog file takes precedence over the bundled catalog. With no built-in models available, ACP waits for configured models instead of accepting the early built-in default. Repeated new/load calls against an already accepted wrong catalog are not a recovery strategy.

Before either ACP lifecycle, write owned `models.json` containing `{}\n` and pass its absolute path through `OPENCODE_MODELS_PATH`. Keep model fetching disabled and the declared global ROOTH configuration unchanged.

Require the positive public gate in the paired tester amendment before any prompt. No production change, HTTP credential discovery or scope expansion. Root may perform R2 capture; final tester writing still awaits captured oracle addendum.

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
