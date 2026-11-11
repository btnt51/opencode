# TESTER BRIEF v1.0.2 — M0.13 mini reference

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
