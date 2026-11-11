# IMPLEMENTATION BRIEF v1.0.8 — M0.12: deterministic run reference

RUN01 plain; RUN02 JSON; RUN03 continue; RUN04 fork; RUN05 textattachment; RUN06 interruption; RUN07 providerfailure; RUN08 evidence/cleanup. Seven ordered CLI cases, one owned service/localhostprovider, no production changes/paidcalls/realcredentials.

Reuse specs/fixtures/rust-m0r1-root-tui-h/provider-contract.md registration/activation/SSE/API sections: rooth/local, primaryrooth steps1, disabledtitle/auto-compaction, explicitHTTPtransport. Global config Path(inner.environment['OPENCODE_CONFIG_DIR'])/'opencode.json' beforestart; bootstrapempty-MCP config frozenunchanged. Original ROOTH/TUI scenario acceptance not partofM0.12.

run emits finalizedtextblocks, notrawproviderdeltas. Plain stepheading stderr; JSON stdoutJSONL, notSSE. Attachment incorporated into admittedusertext as <file> block. Continue selects latestmatchingdirectorytop-levelsession; explicitfork copiespopulatedhistory.

Tester owns ONLY C/rust/e2e/tests/cli-run/test_run.py inclnarrowin-moduleproviderfixture. Frozenharness unchanged; no newgenericrunner/framework. Root owns capture/docs/matrix/publication/OS/Git.

Provider onlyPOST /v1/chat/completions. Success companionindex0 chunks withcase-specificFIRST/LASTmarkers, stop/usage10/4/14/DONE. Interrupt firstchunkthenhold; failure400 JSON {error:{message:'RUN_PROVIDER_FAILURE',type:'invalid_request_error',code:'invalid_request_error'}}. Capture actualfailurecount/retry/errors.

Successfulprompts exactuser+completedassistant, oneproviderrequesteach. Continue reusesJSONsession; forknewforksession/copyhistoryonce/sourceunchanged. Attachment admitted/providerinputcontainsdeclaredfile. SIGINT afterproviderstreambegins and publicactive; boundedclientexit/drain, active/inboxempty; captureactualterminalhistory. Failure visiblyreported/durablyrecorded. Rootpositiveplain/JSONcapturefirst, thenall7 beforefreezingdependentoracles in BOTHbriefs. Do not turnreferencefailuresintosuccess.

Publichelperfullrecordcontract M0.11testerv102. Checks planfirst/onefocusedunittest7cases/AST/diff/canonicalBun/OSaudit/review. OrdinaryCLI60s HTTP10s interruptreap15s fallbackterminate/kill2seach service90s poststop10s; boundedfixturecleanup. CompleteoriginalJSONPRIVATE/hashbound, separate recursive rootprojection. Redactruntimeprovidercredentials/systemrequestcontent perprovidercontract, retainprivatebytes/hashes.

15originalparamresiduals retainM0.29; exactusesonly. Tools/reasoning/permissionbreadth, binary/mediaattachments/retrymatrices/platforms/Rustparity open.

## v1.0.1 — fork provenance and positive setup gate

RUN04 creates distinct TOP-LEVEL fork session with SessionInfo.fork.sessionID===J and fork.boundary provenance; NOT parentID:J child. PreserveJ complete pre-forkexport; capturecopiedmessageidentity before freezingoracle. Sevenbranchesunchanged. Positive setup capturedsuccessfully (notfinalacceptance): plain exit0 stdout RUN_PLAIN_FIRST RUN_PLAIN_LAST+LF, stderr EXACT ESC[0m+LF+"> rooth · local"+LF. JSON exit0/stderrempty, JSONLstep_start/text/step_finish with fullanswer/stop/cost0/usageinput10output4reasoning0cache0/0; generatedIDs/timestampsbindpublicreadbacks. Full7caseoracles stillawaitcapture.

RUN06 afterfirstflushedproviderchunk findtitledsession; publicactive mustcontainSID with {type:'running'} beforeSIGINTonce. Captureexit/actualfallbacks, thenboundedactiveempty/inboxempty/terminalhistory; neverHTTPinterruptsubstitute. Providerrequestbodies/systemtext/globalconfigPRIVATE in separateprivatefiles; noauthheadersrecorded. Publicsafesummaries/hashbindings and rootrecursiveprojectiononly.

## v1.0.2 — held-stream public readback semantics

Held-stream proof: provider firstSSEcontent flushed; publicactive hasSID {type:'running'}; RESTmessages hasincompleteassistant with NO time.completed/terminalfinish (text may beEMPTY). Do NOT require firstchunktext in durableREST or partialCLIanswer: CLI rendersfinalizedblocks. Successfulrelease completeassistant/stop and expectedJSONeventsequence; actualevent-completenessoracles stillawaitfinalgate because initialfullcapture lacked step_finish once. RUN06 SIGINT afterfirstthreeobservations. Preserve originalfailedpartial-textpredicate as superseded oraclemistake, notappdefect/pass. NoextraSSEobserver/framework; sevenbranchesunchanged.

## v1.0.3 — final seven-case oracle and disclosed reference defect

GO for finalwriting. Capture is gate only, notacceptance. RUN01 exit0/stdout EXACT "RUN_PLAIN_FIRST RUN_PLAIN_LAST\n"/stderr EXACT "\x1b[0m\n> rooth · local\n". RUN02–05 exit0/stderrempty, JSONL orderedtypes ONLY [step_start,text,step_finish] OR [step_start,text]. All event/part fields/IDs/timestamps/history/counts remainstrict. For EACHcase functionalPASS requires3events; missingfinish is functionalFAIL, never optional-finishsuccess. Anyothersequence/semanticerror failscharacterization. KnownheldJSONcounterexample remainsdisclosed evenifcurrentrunemits3. M0.12mayaccept truthful referencecharacterization withthisdefect; RUN09 underM6.12 remainsOPEN andrequiresALLsuccessfulJSONemitcomplete3events. No baselineproductionfix/newcurrentcase.

JSONtext full RUN_CASE_FIRST+space+RUN_CASE_LAST. step_start.part.type step-start; text.part.type text/text fullanswer/time.start/end numeric; step_finish.part.type step-finish/reasonstop/cost0/tokens{input:10,output:4,reasoning:0,cache:{read:0,write:0}}. Generatedeventtimestamp numeric, sessionID/part.sessionID==publicSID, part.messageID==currentassistantID, generatedpartIDsstrings. FirstheldJSON RESTassistantmayhaveemptytext/nocompleted/nofinish; this is expected whileproviderfirstflushed/active running. Release thenverifycompleteanswer/stop.

RUN03 Jlatestbefore/reused, appendedoneuser/assistantpair. RUN04 distinctTOPLEVELfork, info.fork={sessionID:J,boundary:{type:'through',messageID:LAST_SOURCE_MESSAGE_ID}}. FirstNcopiedmessages sameallfields EXCEPT regeneratedIDs distinctfromsource; priorIDsnotreused; Jcompleteexportunchanged. Bookkeepingagent-switched/system/idleallowed; doNOTpublishrenderedsystemtext. RUN05 exactdeclaredfilewrapper.

RUN06 firstproviderchunkflushed/publicactive running/incompleteassistant BEFORE oneSIGINT; exit130/stderrempty/JSONL ONLY step_start, nofallback. Drainactive{}+inbox[] BEFOREfixture release. Sessionoutcomeinterrupted; assistanttext EXACT 'RUN_INTERRUPT_FIRST ' (trailingSPACE), finisherror/error{type:'aborted',message:'Step interrupted'}, completednumeric. RUN07 exit1/stderrempty/JSONL step_start,error; error EXACT{type:'provider.invalid-request',message:'RUN_PROVIDER_FAILURE',status:400}; durableassistantcontent[],finisherror/sameerror/completednumeric, outcome failed.

Providerrequests EXACT1percase=7total; failurewithoutretry. Preservetypedmodelidentity/usage/completeprivateorigins. Fullrequestbodies/system/globalconfig PRIVATE separatefiles containing 'private' in filename; safecase/method/path/bodyhash/length summariesonly inmainevidence; noAuthheaders. Rootrecursivepublication stripsallnestedstderr andsensitive runtimeapiKey/systemcopyfields. Finalreport distinguishes referenceacceptance, EACHfunctionalverdict andopenRUN09; no all-seven-functionalPASS claim whenmissingfinish.

## v1.0.4 — inventory accounting only

Authoritative matrix contains FIFTEEN run parameter residual IDs (not sixteen). Handler+15paramownertransfers changes16 existingcase records total; all969 IDs retained. No extra CLIcase or functionalcontractchange.

## v1.0.5 — wire clarification (no scope change)

GET /api/experimental/session/ID/export => {data:{info,messages}}. CLI JSONL errors use TOP-LEVEL error, not part.error. Model refs require providerIDrooth/idlocal, allow extra variant:string. GET /api/plugin?location%5Bdirectory%5D=ENCODED_CWD =>200 {location:{directory:ABS_CWD,...},data:[{id:PLUGIN_ID,state:{status:'active',...},...}]}; opencode.config.agent/provider active, nofailedplugins. These are existing fields/preconditions; 7cases/functionalcriteria unchanged.

## v1.0.6 — observed text-only source counterexample

For EACH successfulJSON RUN02–05, exactreference sequences ONLY [step_start,text,step_finish] (functionalPASS), [step_start,text] (functionalFAIL missingfinish), [text] (functionalFAIL missingstart+finish). AnyothersequenceFAILScharacterization. Fullanswer/fields/durablehistory/session/counts/branchassertions staystrict. Sourcefinalizationrace can discardstep_start too; reconciliationemitsfinaltext. RUN09M6.12 stillrequirescomplete3 ALWAYS; incompleteprofilesnotfunctionalPASS. Preservev105R1unchanged asfailedthen-currentcontract atRUN05; RUN06–07 wereNOTexecuted. Retainbothcounterexamples (heldmissingfinish,FILEtextonly) eveniflaterrunemits3. Boundedcharacterizationenvelopeonlychanges; no newcases/productionedit/functionalcriterionchange.

## v1.0.7 — public contract purity, no requirement change

Publictester receives ONLY observable output sequences/strictfunctionalverdicts/history/counts/publicoperations and ownedtestpath. Internalcause explanations belong implementationbriefonly. Same1/2/3 envelope, strictRUN09complete3, all7cases/unchangedvalidchecks. Freshcontext handoff preserves current work and actual priorfailures.

## v1.0.8 — observed error-only RUN07 output

RUN07 characterizes ONLY [step_start,error] (functionalPASS) or [error] (functionalFAIL missingstart). Exit1/stderrempty; top-levelerror EXACT{type:'provider.invalid-request',message:'RUN_PROVIDER_FAILURE',status:400}. AnyothersequenceFAILScharacterization. ALLpresentfields/durablefailedassistant/history/provider1/no-retry/cleanupremainstrict. Whenstartpresent binditsmessageIDtodurablefailedassistant; error.sessionIDalwaysbindactualsession. Append RUN07actualfunctionalverdict tofunctional_verdicts afterthe4successfulJSONrecords. RUN09M6.12 OPENrequirespositive3[start,text,finish] AND failure2[start,error]. Nevercallerror-onlyfunctionalPASS. PreserveR3FAILunderitscontract: sevenCLIexecuted, latefailurehistoryassertionsNOTreached. Othercases/envelopes/strictfunctionalcriteria unchanged; no newcase/catchall/productionedit.
