# M4.05.a/b implementation brief v1.0.4

BASH01–06: integrated native Rust shell. Implement → native corpus → same commands on original → checks/review/commit. Full M0 not prerequisite; parent M4.05/full parity open.

BASH01: opt-in --tool-policy shell with logical step accounting; advertise/execute native tool shell. Preserve policies/defaults/text-only TUI. Args {command:string,workdir?:absolute-directory,timeout?:integer-ms}; foreground only; reject unknown/background/timeout0 before spawn. Default configureddirectory/timeout120000ms; accepted1..120000. Explicit trusted-host policy, not synthetic permissiongrant.
BASH02: /bin/bash --noprofile --norc -c COMMAND, own processgroup, separate piped stdin/stdout/stderr. Close stdin immediately (EOF; nointeractiveinput). Inherit controlledhostenv. Drain both outputs concurrently, stream boundedchunks and finalseparateresults. Successwrites131072stderrbytes BEFOREstdout. Retain262144bytes/stream maximum, explicittruncation, continuedrain.
BASH03: exit7 and SIGSEGV become toolresults; modelcontinues, sameagent answersnextrequest. ResultJSON {stdout,stderr,exit:int|null,signal:int|null,timedOut:bool,cancelled:bool,truncated:bool}. Persisttoolcontent/matchingcallID.
BASH04: timeout/session.interrupt terminate/reap ownedgroup, drain/close streams beforeterminalack. Gracefultermination thenboundedkill. Responsivecancel; nomodel/toolretryaftercancel; nodescendant delayedmarker.
BASH05: publicannex sixcases; genuineoriginal shellHTTP comparison. Originalcombinesstreams; differencesexplicit, neverclaimsameAPI. Same-processaliveproofnative.
BASH06: recordbuild/argv/provider/tool/history/process/cleanup evidence, noexternalmodels/secrets. Processseparation not sandboxagainstmaliciousparentsignal/hostOOM/filesystemaccess.

Technical: echodispatch in physical agent.rs/logical agent/logical.rs; integrate logicalnativepath/existingcancelcoordinator, noJShostbash. Productionownership ONLY rust/cli/src/agent.rs, rust/cli/src/agent/logical.rs, new rust/cli/src/agent/shell.rs. Existinglibc suppliesgroupsignaling, no Cargo/dependencychangeexpected. ReturnessentialextraownershipneedBEFOREedit. Neveredittests/briefs/settings. Othersworkinworkspace; preserveedits.

Testerowns rust/e2e/tests/native-shell/test_shell.py; rootownsdocs/runtime/originalcomparison/Git. Rootfocusednative+sameoriginalcases+affectedexistingecho/canceltests, fmt/clippy/cargotest/canonicalBun, finalreview. Noinventorycampaign/backgroundjobs/fullpermissionUI/TUIexpansion.

## Foreground/event clarification v1.0.1

Foreground means tool awaits command completion. Reject unsupported background JSON argument/unknownfields; do not restrict valid Bash syntax. Commands may create children with & and wait; whole owned group remains subject to timeout/cancel cleanup. No background-job API.
Shared events: tool.started {sessionID,itemID,callID,name:"shell",pid}; tool.output {sessionID,itemID,callID,name:"shell",stream:"stdout"|"stderr",text:string}; tool.completed {sessionID,itemID,callID,name:"shell",content:string containingresultJSON}. text is chunk field; content is serializedfinalresult. Cases/results/deadlines unchanged.

## Test operation clarification v1.0.2

No production change/scenario expansion. Single JSONLdispatcher peragent consumesreadiness/replies/events; waitREADYthroughthatdispatcher. Everylaunchedprocess hasdistinctfreshDBpath; ownedprojectmaybeshared. Registereachagentcleanup immediatelyafterspawn BEFOREawaitingREADY; independentcleanupattempts andactualclose/reap outcomes retainedwithin10s evenafterearliersetupfailure. Sixcases/protocolunchanged.

## Live streaming observation v1.0.3

No production change/newscenario. TimestampJSONLframes immediatelyatstdoutreaderreceipt BEFOREserialization/diskwrites. OnfirstOUT receipt retainimmediatepublicownedchildobservation usingtool.started.pid: alive ANDnonzombie (PIDexistencealoneinsufficient). OUTmustprecedeLAST/tool.completed; preservecommand0.3shold/exactstdout/131072stderr/correlation. Requireactualliveprogress, NOTarbitraryminimumtimegap. Own/procobservation isallowed; noagentinternals. Preserveearlierfailedruns.

## Incremental UTF-8 consistency v1.0.4

BASH02: preserve incompleteUTF8betweenpipereads; concatenatedtool.output.text perstream equalsfinalretainedresult. FinalizeincompleteEOF/truncationconsistently. Bytecaps/concurrentdrain/cancel/deps unchanged. Existing successONLY adds afterflushedEOF: os.write(1,bytes([0xD0]));time.sleep(0.15);os.write(1,bytes([0xAF,0x0A])); thenexisting0.3hold/LAST. Expectedstdout EXACTpreviousplainlines OUT / ownedcwd / VALUE / EOF plusЯ+LF beforeLAST; no newCWD=/ENV=labels. Stderr131072E unchanged. KeepfirstOUTliveness/chunkconcat/results/cleanup; sixcases. Originalsamechangedcommand, completeoutputreadAFTERterminal; onlycancelpollsREADY. Same3productionpaths/testowner, nodeps/framework. Existingordinarytimeout/cancelcoverage alsoqualifiesM4.05.b, no duplicatework; acceptanceaftervalidation/affectedreview.
