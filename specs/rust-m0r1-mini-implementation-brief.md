# IMPLEMENTATION BRIEF v1.0.2 — M0.13 mini reference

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
