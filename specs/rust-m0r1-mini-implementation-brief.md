# IMPLEMENTATION BRIEF v1.0.8 — M0.13 mini reference

MINI01 default/new input; MINI02 continue/limited replay; MINI03 explicit fork/model/agent/no-replay; MINI04 default replay; MINI05 demo; MINI06 interruption; MINI07 evidence/cleanup. Six ordered real-production PTY launches, one owned managed service/provider; no production changes.

Mini needs TTY stdout. Reuse TestMcpList environment/runtime/service cleanup from M0.11 public contract; test_tui_mvp.answer_terminal_queries plus pyte. Narrow in-module PTY/provider orchestration only, no newgenericframework. Tester owns ONLY C/rust/e2e/tests/cli-mini/test_mini.py. Root owns captures/docs/matrix/OS/Git/publication; frozen helpers unchanged.

Global ROOTH config specs/fixtures/rust-m0r1-root-tui-h/provider-contract.md, defaultrooth/local/rooth, title disabled/auto-compactionfalse. Authorized extension: add primary rooth-explicit (modelrooth/explicit/systemReturnplaintext/steps1), add models.explicit samecapabilities/limits aslocal, sameprovider/package/ownedHTTPorigin/key. Phase3 explicit values differ defaults, requestmodel+session/assistant proveoverride. Other phases model local.

Public normalquit /exit+Enter. RunningEscape×2 within5s interrupts; thenactive/inboxdrain andnormalquit. Continue latestmatchingdirectory; fork top-level fork.sessionID; replaydefaultenabled/replay-limit bounds retrievedmessages. Demo renderspreview/no provider. --no-replay valid.

After defaultphase create/export empty template; publicimport ses_mini_seed/titleMINI_SEED, agentrooth/modelroothlocal, four typedusers MINI_HISTORY_1..4 uniqueIDs. Sixphases: defaultnew/manualinput; continue replaylimit2/manualinput; explicitserver+fork+noreplay+differentmodel/agent+initialprompt; seedreopen defaultfullreplay/noinput; demo initial/fmttextmarker; newheldproviderinitialprompt/Escape×2. Exactargv/publicinterfaces in testerbrief. Expected4providerrequests captureconfirms.

RootinitialcaptureALL6 before writerGO settles ready/footer/frame/exit/replay/demo/interrupthistoryoracles. Preserve actualreferencefailure separately fromfunctionalPASS; don'tsilentlyrelax. Sourcehistorypreservedfork/replay/demo; exactnewprompts/answers/selection/no duplicates/config/identity.

Bounds startup/answer90s, interruptdrain15s, quit10s fromFIRSTquitinput, fallbackterminate/kill2seach, HTTP10s/service90s/poststop10s; boundedfixtureworkers. Recordactualfailedlaunch/timeout/partialbytes/exit/reap/fallbackbeforepropagation. FulloriginalJSON/providerrequests/system/config/rawPTYprivate/hashbound; rootseparatesanitizedprojections. Planfirst/onefocusedsixphaseunittest/AST/globalnames/diff/Buncheck/OS/review. Preserve11originalparamoperations/variantsM0.29; standalone/resize/keymap/error/platform/nativebreadthopen; RUN09M6.12open.

## v1.0.2 settled public predicates

MINI01 default/new selection is proved by assistant agent/model, provider request and UI. SessionInfo agent/model may be absent; if present they agree. MINI03 explicit selections remain required on SessionInfo and assistant.

MINI04 must render MINI_HISTORY_1..4, MINI_CONTINUE_INPUT and the settled assistant answer MINI_CONTINUE_FIRST MINI_CONTINUE_LAST. Retain chronological VT/scrollback through the answer; early user-only frames are insufficient.

MINI05 must show a separate rendered preview body MINI_DEMO_MARKER, distinct from command echo and editable composer. Prefer a standalone trimmed body line, retaining the actual frame. Demo creates one real empty session, preserves earlier sessions and issues zero provider requests.

MINI06 first Escape shows Press esc again to interrupt; second within5s drains active/inbox BEFORE fixture release. Durable outcome interrupted; assistant text `MINI_INTERRUPT_FIRST ` (trailing space), finish error, error {type:aborted,message:Step interrupted}. Then /exit exits0. Held interrupt fixture closes after release without final answer chunks. Retain actual fixture errors privately; unexpected errors are not silently ignored.

Affected replay/demo follow-up waits bounded90s. No new scenario/model call; final qualification covers all six phases. Public import of verified post-continue transfer is permitted for follow-up setup. No application defect established by the quick frames.

## Captured public output oracles (v1.0.2)

Ready header contains `oc mini vlocal` and owned project directory; input prompt accepts text, footer contains `rooth · local` and `ctrl+p menu`. Ignore terminal probe residue and dynamic duration. NEW answered frame shows `› MINI_NEW_INPUT` and `MINI_NEW_FIRST MINI_NEW_LAST`. CONTINUE before input shows only `MINI_HISTORY_3`, `MINI_HISTORY_4`; after input, `› MINI_CONTINUE_INPUT` and `MINI_CONTINUE_FIRST MINI_CONTINUE_LAST`. FORK shows prompt and `MINI_FORK_FIRST MINI_FORK_LAST`, footer `rooth-explicit · explicit`; no history markers. REPLAY shows, in order, MINI_HISTORY_1..4, MINI_CONTINUE_INPUT, then MINI_CONTINUE_FIRST MINI_CONTINUE_LAST. DEMO shows command echo `› /fmt text MINI_DEMO_MARKER` followed by standalone trimmed line `MINI_DEMO_MARKER`. No extra provider request in REPLAY/DEMO; demo new session has empty messages. All six normal quits exit0, empty separate stderr, no fallback. Interrupt exact hint and durable facts are specified above.

## v1.0.3 — contract recheck after static corrections

No application defect established, no production change/seventh scenario. Tester owns only test_mini.py. Discover distinct top-level fork by public inventory difference; verify fork.sessionID/boundary, never child discovery. Compare entire source message prefix with copied fork prefix modulo regenerated IDs; bookkeeping is legitimate; uniquely select newly appended user/assistant. Complete activation/plugin/catalog preflight, validating required fields and permitting extras. Successful admissions require completed assistant/succeeded outcome; interrupt requires completed error/interrupted outcome. Read-only replay/demo preserve earlier histories/identity. Distinguish PTY EOF from actual process completion; record every actual fallback action/result and partial evidence. HTTP preserves known status, partial bytes and read errors. Bounded cleanup proves listener and ALL handlers ended. One consolidated affected static review before existing six-phase runtime gate. Eleven residuals/privacy/RUN09 unchanged.

## v1.0.4 — public activation/plugin schemas

Both endpoints use encoded location%5Bdirectory%5D=ENCODED_BOOTSTRAP. GET /api/integration success200 {location:{directory:ABS_BOOTSTRAP,...},data:[...]}. GET /api/plugin success200 {location:{directory:ABS_BOOTSTRAP,...},data:[{id:STRING,state:{status:STRING,...}},...]}; require opencode.config.agent and opencode.config.provider entries state.status active; no entry state.status failed. Extra fields/entries allowed. Retry activation ONLY HTTP503 with COMPLETE top-level JSON object code service_starting or service_stopping (extra fields allowed, no location/data envelope). Max5 attempts,10s/request,200ms between eligible retries. First valid200 stops retries; other status/code/malformed body/transport failure/exhaustion fails setup and is recorded. Six scenarios/all other requirements unchanged.

## v1.0.5 — fixture installation precondition

Choose inner.root / "project" as bootstrap Path, but DO NOT create that directory before _install_runtime(): the documented installer creates/populates it. Set profile_roots/bootstrap, then _configure_environment() and _install_runtime() ONCE; preserve registered cleanup. No scenario/oracle changes. R1 setup failure completed zero mini scenarios and launched zero applications; no mini runtime conclusion is supported.

## v1.0.6 — correct approved provider timing and complete phase evidence

R2 exercised an UNAPPROVED positive fixture hold and extra pre-interruption visible-text predicate; it does not establish failure of approved positive-stream profile. Retain R2 FAIL, five later phases unexecuted. Six scenarios/four expected requests/exact final oracles unchanged.

NEW/CONTINUE/FORK: send FIRST, LAST, finish-stop, DONE promptly in sequence, with NO wait for visible FIRST or controller release between chunks. ONLY INTERRUPT is held after its first flushed chunk. Gate first Escape on provider first-chunk FLUSH plus public active execution, NOT visible MINI_INTERRUPT_FIRST. Observe exact hint, second Escape within5s, exact durable interrupted state and active/inbox drain BEFORE releasing fixture. Fixture hold timeout is fixture failure; retain actual requests/errors, never classify truncated fixture response as approved app scenario.

After observing process completion, nonblocking-drain all AVAILABLE PTY/stderr bytes, feed retained terminal bytes through existing decoder/VT parser, save final frames. EIO is EOF; retain other read failures. NO new waiting window. Evaluate any interrupt FIRST-marker assertion across COMPLETE phase frames INCLUDING post-exit output: captured FIRST appeared ONLY after exit, not before Escape/interrupted idle/quit. Durable text MINI_INTERRUPT_FIRST plus trailing space, aborted/Step interrupted, interrupted outcome, hint, drain-before-release, provider counts and normal /exit0 remain strict. No production change/additional scenario.

## v1.0.7 — displayed replay versus model context

R4 failed under its executed test; all6processes exited normally and cleanup passed. Extra context-truncation assertions were not approved behavior, no app defect established. No production change/additional scenario. --replay-limit/--no-replay govern DISPLAYED replay; they do NOT require removing conversation history from provider requests. Retain all UI replay assertions.

Wire positive checks: CONTINUE has known HISTORY1..4 then MINI_CONTINUE_INPUT in order (full marker names MINI_HISTORY_N). FORK has HISTORY1..4, MINI_CONTINUE_INPUT, MINI_FORK_INPUT in order, copied assistant answer MINI_CONTINUE_FIRST MINI_CONTINUE_LAST present, last user text exact MINI_FORK_INPUT. NEW/INTERRUPT include current input without earlier fixture-conversation markers. Verify known occurrences/order/current prompt, NOT fixed total provider user-record count; other request content remains PRIVATE and is not an oracle. Keep full originals private; public marker summaries/hashes only. All durable history/final text/model/agent/four requests/normal exits/cleanup remain strict.

## v1.0.8 — existing MINI07 failure retention and quit deadline

Persist EACH complete source-status/version preflight result BEFORE assertions or propagation, including setup failures before main evidence object exists. Preserve available streams/errors/timing/lifecycle privately/hash-bound. Normalquit requires actual process completion AND reap within10s of FIRST quit input; exit0 after deadline is failure. A recorded quit-deadline breach fails EVERY phase INCLUDING INTERRUPT; later exit0 must not override it. Six scenarios/frozen helpers unchanged. R5 remains passing observation pending acceptance; perform affected correction/review and full R6 gate.
