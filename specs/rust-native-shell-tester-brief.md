# M4.05.a/b tester brief v1.0.4

BASH01–06: sixpublicscenarios in annex. Planfirst; ownonly rust/e2e/tests/native-shell/test_shell.py. Freshcontext; noproduction/helper/privateDBinspection. Rootrunsapps, testerASTonly.

Supplied RUST_BIN agent --db ABS_DB --directory ABS_PROJECT --base-url LOCAL_PROVIDER/v1 --model fixture --bun ABS_BUN --host ABS_BRIDGE_HOST --step-accounting logical --restart-recovery managed --tool-policy shell --max-steps 4 --timeout-ms 5000. Freshownedroots, syntheticBASH_TEST_VALUE=VALUE, nopaidmodels/providerkeys. Runtimepaths suppliedenv.

JSONL publicrequests: {id:1,op:"session.create",sessionID:"case"}; {id:2,op:"session.prompt",sessionID:"case",itemID:"input",text:"CASE",resume:false}; {id:3,op:"session.resume",sessionID:"case"}; {id:4,op:"session.history",sessionID:"case"}; {id:5,op:"session.interrupt",sessionID:"case",awaitSettlement:true}; {id:6,op:"close"}. Replies {id,ok:true,result} or {id,ok:false,error:{code,message}}; eventsinterleave.

Localprovider OpenAI-compatible SSE: firstrequest returns choiceindex0/functiontoolcall shell/annexarguments/finish_reasontool_calls/[DONE]; nextrequestmustcontainmatchingtoolresult, returnCASE_DONE text/stop/DONE. Success/exit7/signal/timeout exactly2requests; cancelNOsecondrequest. Freshtextprompt toSAMEprocess aftereachscenario → NEXT_DONE.

Events tool.started {sessionID,itemID,callID,name:"shell",pid}; tool.output samecorrelation+stream stdout|stderr+text; tool.completed samecorrelation+content resultJSON. Result {stdout,stderr,exit:int|null,signal:int|null,timedOut:bool,cancelled:bool,truncated:bool}. Concatenatedchunks equal retainedresults in untruncatedcorpus; toolresults persist inpublichistory/matchingcallID. stdinEOF, nointeractiveinputclaim. Outputcap262144bytes/stream, concurrentdrain/stream, timeout1..120000/default120000. Rejectunknown/background/timeout0 beforechildspawn. Disabledpolicy none neveradvertises/executesshell/marker; retainexistingprotocolfailure thennexttextworks. First5 share1shell-enabledagent, sixthseparate noneagent.

Rootownsoriginalcomparison using acceptedsource-runtime/TestMcpList publicsetup, syntheticauth andGET/api/info. POST /api/shell?location[directory]=PROJECT body{command,cwd,timeout}→{location,data:ShellInfo}; pollGET/api/shell/ID; outputGET/api/shell/ID/output?cursor=N&limit=262144→{location,data:{output,cursor,size,truncated}} untilcursor=size; cancelDELETE/api/shell/ID→204. Sourcecombinesstreams; comparedeclaredbytes/markers/status, preservesignalencodingdifference. Nodirectoutputfiles/privateendpointdiscovery. Native≤5ssettlementaftertimeout/interrupt, ordinaryscenario≤10s, close≤10s. Saveoperations/partials/errorsBEFOREassertions; independentcleanup. RootOSwitness. Pipesnotfullsandbox.

Emit PUBLIC casecommands/arguments/projectcwd/expectedmarkers and nativetoolobservations into ROOT_SHELL_ARTIFACT_DIR for root same-commandoriginalcomparison AFTERRustimplementation. Nooriginalimplementation/sourcecaptures to tester. Need publiccontractquestions throughcoordinator.

## Foreground/event clarification v1.0.1

Foreground means tool awaits command completion. Reject unsupported background JSON argument/unknownfields; do not restrict valid Bash syntax. Commands may create children with & and wait; whole owned group remains subject to timeout/cancel cleanup. No background-job API.
Shared events: tool.started {sessionID,itemID,callID,name:"shell",pid}; tool.output {sessionID,itemID,callID,name:"shell",stream:"stdout"|"stderr",text:string}; tool.completed {sessionID,itemID,callID,name:"shell",content:string containingresultJSON}. text is chunk field; content is serializedfinalresult. Cases/results/deadlines unchanged.

## Test operation clarification v1.0.2

No production change/scenario expansion. Single JSONLdispatcher peragent consumesreadiness/replies/events; waitREADYthroughthatdispatcher. Everylaunchedprocess hasdistinctfreshDBpath; ownedprojectmaybeshared. Registereachagentcleanup immediatelyafterspawn BEFOREawaitingREADY; independentcleanupattempts andactualclose/reap outcomes retainedwithin10s evenafterearliersetupfailure. Sixcases/protocolunchanged.

## Live streaming observation v1.0.3

No production change/newscenario. TimestampJSONLframes immediatelyatstdoutreaderreceipt BEFOREserialization/diskwrites. OnfirstOUT receipt retainimmediatepublicownedchildobservation usingtool.started.pid: alive ANDnonzombie (PIDexistencealoneinsufficient). OUTmustprecedeLAST/tool.completed; preservecommand0.3shold/exactstdout/131072stderr/correlation. Requireactualliveprogress, NOTarbitraryminimumtimegap. Own/procobservation isallowed; noagentinternals. Preserveearlierfailedruns.

## Incremental UTF-8 consistency v1.0.4

BASH02: preserve incompleteUTF8betweenpipereads; concatenatedtool.output.text perstream equalsfinalretainedresult. FinalizeincompleteEOF/truncationconsistently. Bytecaps/concurrentdrain/cancel/deps unchanged. Existing successONLY adds afterflushedEOF: os.write(1,bytes([0xD0]));time.sleep(0.15);os.write(1,bytes([0xAF,0x0A])); thenexisting0.3hold/LAST. Expectedstdout EXACTpreviousplainlines OUT / ownedcwd / VALUE / EOF plusЯ+LF beforeLAST; no newCWD=/ENV=labels. Stderr131072E unchanged. KeepfirstOUTliveness/chunkconcat/results/cleanup; sixcases. Originalsamechangedcommand, completeoutputreadAFTERterminal; onlycancelpollsREADY. Same3productionpaths/testowner, nodeps/framework. Existingordinarytimeout/cancelcoverage alsoqualifiesM4.05.b, no duplicatework; acceptanceaftervalidation/affectedreview.
