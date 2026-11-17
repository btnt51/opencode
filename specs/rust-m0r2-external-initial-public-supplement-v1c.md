# Public tester supplement v1c — EX01–06

Original v1/v1a/v1b remain normative; twelve-case oracle unchanged. Attempt1 stopped
at missing script before compiler or target. Complete inputs before coordinator gates.

Package script:
```json
"typecheck": "bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json"
```
Strict typing must actually execute/pass. Use synchronous Effect.gen(function* ...);
yield JavaScript asynchronous work through Effect.promise(async ...). Narrow Effect
results by _tag before success/failure and casekeys before map indexing. Check actual
status404 before projecting. Awaited file(...).text() is string, not Promise.
404 request Connection: close; release responsebody. Refusal uses real node:net.connect
to saved numeric loopbackport; only safely narrowed code ECONNREFUSED passes. No fetch
failure/privatecause substitute. Retain OAuth attempt/listener identity immediately
after successfulbegin; guarantee cancellation on every laterfailure. Failed results
retain partial resources, unfinished fields maynull, and separatecleanup errors;
normal results require allv1a fields. Never manufacture missing markers afterdisposal;
start insidebothproviders,end afterfullyscopedsettlement,onceeach.

Watch concurrently BEFORE blockingbasecall, waiting actualspawncheckpoint. Never
prewrite/assume PID registration. Actual passeddeadline min(callStart+75,overall).
Malformed/duplicate/wrongPID complete markersfail; only incompleteinprogress JSON
mayawait completionwithin deadline. Three discovered unittestmethods exercisethree
realcontrollers; at least3executed/allPASS. Expectednegativeprobe onlyitsfailureoracle.

## Base parent API mapping

run_case returns andpersists <evidence>/<case>.parent.json. Normal shape:
```text
schemaVersion:1,case:requestedCase,childrenStarted:1,receivedSignal:null,
operationError:null,cleanupError:null,cleanupErrors:[],
child:{pid:positiveInteger,pgid:sameInteger,commandKind:"OWNED_PROCESS",
 exitCode:0,exitSignal:null,observedExitAt:UTCISO,reaped:true,reapedAt:UTCISO,
 signalsSent:[],stdoutPath:string,stderrPath:string},
childResultPath:null,evidenceCopiedAt:UTCISO,
rootCleanup:{root:ownedRoot,allocated:true,removed:true,startedAt:UTCISO,
 completedAt:UTCISO,error:null,remover:{pid:positiveInteger,exitCode:0,
 exitSignal:null,reaped:true,reapedAt:UTCISO}},completedAt:UTCISO
```
Exit/reap are nestedunderchild. childResultPath null isexpectedOWNED_PROCESS mode.
Independentlyread <evidence>/<case>.evidence/result.json. Require copiedchild.completedAt
≤child.observedExitAt≤child.reapedAt≤evidenceCopiedAt≤rootCleanup.startedAt
≤rootCleanup.completedAt≤parent.completedAt; remover.reapedAt≤rootCleanup.completedAt.
Ownedroot must actuallybeabsent, includingsymlink. Factoryfailure projection remains
result.failure._tag AISDK.InitError and direct.providerID stringexternal-owned.

Inheriteddriver owns signals duringrun_case. Consume receivedSignal, terminate/join
monitor,preserveevidence,stopremainingcases,exit143SIGTERM/130SIGINT. Neverpatch/reset
driverglobals. Watchdog childgroupsignals recordedseparately inEXTERNALreceipt.
