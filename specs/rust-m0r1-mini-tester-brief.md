# TESTER BRIEF v1.0.8 — M0.13 mini reference

Plan FIRST. Own ONLY tests/cli-mini/test_mini.py; no production/helper source/privateartifact inspection. Root executesapps/tests; ASTstaticonly.

PUBLICcompanions: specs/rust-m0r1-source-runtime.md; specs/rust-m0r1-session-delete-tester-brief.md v1.0.2 (TestMcpList composition/fullreturnkeys/serviceops); specs/fixtures/rust-m0r1-root-tui-h/provider-contract.md registration/catalog/SSE/API sections ONLY. Compose moduleimporttest_mcp_list, registercleanup THEN inner.setUp() BEFORErootaccess; emptybootstrapinstallONCE. Parentos.environ ROOTinputs; addmini namespace/milestones; inheritedcleanup. Returnkeys process_started/exit/stdout/stderr/timed_out/reaped/signal/elapsed_seconds/completed_monotonic/completed_at_utc; preservefallbackfacts. Basic opencode/mcp-list-test-password, ownnonzeroportheldthroughsetters, markservicepossiblebeforestart.

GlobalROOTHconfig beforestart; preserveglobal+bootstrapbytes. AuthorizedadditionONLY: primaryagent rooth-explicit={mode:'primary',model:'rooth/explicit',system:'Return plain text.',steps:1}; providers.rooth.models.explicit duplicateslocalcapabilities/limits. Sameownedorigin/synthetickey/package. Defaultmodelrooth/local, defaultagentrooth; title/compactiondisabled. Catalogsbothagents/modelsactive/enabled. Modelrefs allowoptionalvariantstring. Phase3mustselectrooth-explicit/rooth/explicit inSessionInfo+assistant; providerrequestmodel explicit. Otherphasewiremodel local.

PTY160x40,TERMxterm-256color, stdin/stdoutPTY, separate stderr; incrementalUTF8 into pyte retainingframes/scrollback. Import MODULE test_tui_mvp from C/rust/e2e/test_tui_mvp.py; declaredfunction answer_terminal_queries(master:int,data:bytes,answered:freshset[int|str])->None mutatesanswerset/writesterminalreplies. RootfreezesmoduleSHA fa128ce24f31a1d44887507a8a4386f32c83de59aa172d110edaea55c970c125. PYTHONPATH C/rust/e2e, tests/cli-mcp, R/rust/target/tui-python-deps. Nohelper-sourceinspection/install.

Sixphases (P suppliedprefix,U ownserviceURL):
1 P mini. Aftercapturedready type MINI_NEW_INPUT+Enter; onenewsession/answer.
2 Seedhistory, then P mini --continue --replay-limit 2. Beforeinput latest2seedmarkersONLY; typeMINI_CONTINUE_INPUT+Enter, answerinseed.
3 P mini --server U --session ses_mini_seed --fork --no-replay --model rooth/explicit --agent rooth-explicit --prompt MINI_FORK_INPUT. OPENCODE_PASSWORD syntheticservicepassword. Distincttopfork/provenance/sourceunchanged, answer/nohistoricalreplay.
4 P mini --session ses_mini_seed. Defaultfullreplay allseedmarkers; noinput/providerrequest.
5 P mini --server U --demo --prompt "/fmt text MINI_DEMO_MARKER". Localpreviewmarker/zeroproviderrequests.
6 P mini --model rooth/local --agent rooth --prompt MINI_INTERRUPT_INPUT. Afterfirstproviderflush/publicactive, Escape; observehint; Escapeagainwithin5s; drainBEFOREfixturerelease, thennormalexit.

Eachphase idlequit /exit+Enter; PTYclose/EOF NOTnormalquit. Startup/answer90s, interruptdrain15s, normalquit10sfromFIRSTinput; fallback2seach; HTTP10s/service90s/poststop10s. NarrowownedPopen/PTY/localHTTPfixtureauthorized; recordbeforelaunch/alltimeouts/partialBYTEstreams/actions/actualexit+reapbeforeerror. No replacementrunner/framework/sanitizer.

Seed POST/api/session title/location plusagentrooth/model{providerID:'rooth',id:'local'}; export /api/experimental/session/ID/export=>{data:{info,messages:[]}}. Cloneinfo idses_mini_seed/titleMINI_SEED/agent/model; import4users{id:'msg_mini_seed_N',type:'user',time:{created:T+N},text:'MINI_HISTORY_N',files:[],agents:[],skills:[]} N1..4. POST/api/experimental/session/import {info,messages,location:{directory:bootstrap}}200. Publiclatest-directorylist beforecontinue identifiesseed.

ProviderPOST/v1/chat/completions SSEcompanionpattern withMINIcaseFIRST/LASTmarkers; onlyinterruptheld. Expected4requests captureconfirms. Detail/messages/export/inbox/active/info publicenvelopes percompanions; verifyexactprompts/answers/model/agent/selection/history/no duplicates/config/identity. FULL6captureoraclesawaitGO BEFOREdependentassertions. Fulloriginalevidence/requests/system/config/rawPTYPRIVATE/hashbound, rootsafeprojection. Onefocusedsixphaseunittest, 11paramresidualsM0.29; no broad/nativequalification; RUN09open.

## v1.0.2 settled public predicates

MINI01 default/new selection is proved by assistant agent/model, provider request and UI. SessionInfo agent/model may be absent; if present they agree. MINI03 explicit selections remain required on SessionInfo and assistant.

MINI04 must render MINI_HISTORY_1..4, MINI_CONTINUE_INPUT and the settled assistant answer MINI_CONTINUE_FIRST MINI_CONTINUE_LAST. Retain chronological VT/scrollback through the answer; early user-only frames are insufficient.

MINI05 must show a separate rendered preview body MINI_DEMO_MARKER, distinct from command echo and editable composer. Prefer a standalone trimmed body line, retaining the actual frame. Demo creates one real empty session, preserves earlier sessions and issues zero provider requests.

MINI06 first Escape shows Press esc again to interrupt; second within5s drains active/inbox BEFORE fixture release. Durable outcome interrupted; assistant text `MINI_INTERRUPT_FIRST ` (trailing space), finish error, error {type:aborted,message:Step interrupted}. Then /exit exits0. Held interrupt fixture closes after release without final answer chunks. Retain actual fixture errors privately; unexpected errors are not silently ignored.

Affected replay/demo follow-up waits bounded90s. No new scenario/model call; final qualification covers all six phases. Public import of verified post-continue transfer is permitted for follow-up setup. No application defect established by the quick frames.

## Captured public output oracles (v1.0.2)

Ready header contains `oc mini vlocal` and owned project directory; input prompt accepts text, footer contains `rooth · local` and `ctrl+p menu`. Ignore terminal probe residue and dynamic duration. NEW answered frame shows `› MINI_NEW_INPUT` and `MINI_NEW_FIRST MINI_NEW_LAST`. CONTINUE before input shows only `MINI_HISTORY_3`, `MINI_HISTORY_4`; after input, `› MINI_CONTINUE_INPUT` and `MINI_CONTINUE_FIRST MINI_CONTINUE_LAST`. FORK shows prompt and `MINI_FORK_FIRST MINI_FORK_LAST`, footer `rooth-explicit · explicit`; no history markers. REPLAY shows, in order, MINI_HISTORY_1..4, MINI_CONTINUE_INPUT, then MINI_CONTINUE_FIRST MINI_CONTINUE_LAST. DEMO shows command echo `› /fmt text MINI_DEMO_MARKER` followed by standalone trimmed line `MINI_DEMO_MARKER`. No extra provider request in REPLAY/DEMO; demo new session has empty messages. All six normal quits exit0, empty separate stderr, no fallback. Interrupt exact hint and durable facts are specified above.

## v1.0.3 — existing MINI01–07 contract clarification

Six phases only. Before MINI03 retain top-level IDs and complete source export. Require exactly one new TOP-LEVEL fork, absent parentID, fork.sessionID ses_mini_seed, fork.boundary {type:through,messageID:LAST_SOURCE_MESSAGE_ID}. Compare complete copied prefix with source messages modulo regenerated IDs. Uniquely select new fork user/assistant from APPENDED span; full session legitimately has copied users/assistants/bookkeeping. MINI01 adds one pair; MINI02 preserves four seeded users and adds one pair.

Successful new assistant: exact answer, finish stop, numeric time.created/completed, selected agent/model, no error; session outcome succeeded. Model references allow additional string variant. MINI03 session AND assistant explicit selection, source export unchanged. Snapshot existing histories/identity before/after MINI04/05; replay admits nothing, demo adds exactly one empty session/preserves earlier sessions/zero requests. View timestamps may change.

Preflight BEFORE catalogs: GET /api/integration with encoded location; at most5 attempts, retry ONLY valid complete-object503 code service_starting/service_stopping, HTTP10s/200ms between attempts. Then GET /api/plugin same location: config.agent/config.provider IDs exactly opencode.config.agent/opencode.config.provider active, no failed plugin. Then agent/model inventories: matching location envelopes, both declared agents/models, disabled title ABSENT, zero provider requests. Assert declared capability/limit fields; extra fields allowed. Supplied sourcepreflight argv must return exact stopped+LF; P --version exact opencode vlocal+LF.

PTY master errno.EIO can indicate terminal EOF: record stream closure, independently obtain actual process outcome within existing deadline. EOF alone never proves normal quit; other read failures fail. Record every actual terminate/kill attempt, result and bounded reap, INCLUDING exceptional cleanup. Preserve available raw bytes/frames/stderr before propagation; never infer unsent actions.

HTTP retains known status, elapsed time and available body bytes on read failure, including IncompleteRead.partial; label partial versus complete. Release held responses and prove listener AND all owned handlers finished within bounded cleanup, retaining completion/errors. Listener alone insufficient. MINI06 requires completed aborted assistant/interrupted outcome, active/inbox drained BEFORE release, then normal /exit0. Existing strict frames/counts/privacy/cleanup preserved.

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
