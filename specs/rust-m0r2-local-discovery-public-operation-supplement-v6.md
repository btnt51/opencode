# Public schema/operation appendix v6 — LOCAL01–06

Four/17 unchanged. All serialized at/*At fields below are UTC ISO-8601 endingZ;
Python absolute deadlines are time.monotonic() seconds,not UTC timestamps.

## Identity and clock

Existing <OPENCODE_TEST_ROOT>/<scenario>/lifecycle.jsonl remains:

```json
{"event":"before-app-disposal","at":"<UTC ISO>","pid":123}
{"event":"after-app-disposal","at":"<UTC ISO>","pid":123}
```

No caseID field; correlate scenario directory/CLI/PID. One matching pair with
start≤end≤start+10000ms. Convert recorded start to parent monotonic deadline by
publicv5a; never grant extra10s from observation. Preserve marker format.

ErrorRecord = {stage:string,name:string,message:string,code:string|null}.
No stacks/private causes. Unknown codes projected only after string narrowing.

## Child <root>/<scenario>/result.json

```text
{
 schemaVersion:1,scenario:string,pid:number,
 appPort:number|null,fixturePort:number|null,
 fixtureStopStartedAt:string|null,fixtureStoppedAt:string|null,
 refusals:[{listener:"app"|"fixture",port:number,startedAt:string,
            observedAt:string,code:string|null,error:ErrorRecord|null}],
 operationError:ErrorRecord|null,cleanupError:ErrorRecord|null,
 cleanupErrors:ErrorRecord[],completedAt:string
}
```

cleanupError is first cleanup failure; cleanupErrors retains all in order. Normal
four-case acceptance: saved numeric ports; completed app scope marker before fixture
stop start; fixtureStoppedAt only after awaited stop; one real TCP probe per listener,
codeECONNREFUSED/errornull; both probe starts≥fixtureStoppedAt; no operation/cleanup
errors. Connection success recordsCONNECTED and fails; other/nonstring/missing codes
fail. Stop failure remains recorded while applicable probes are attempted; no fake
successful timestamps. Write child record even after operation failure; parent retains
it before root removal.

## Parent <runtime-evidence>/<scenario>.parent.json

```text
{
 schemaVersion:1,case:string,childrenStarted:number,
 receivedSignal:"SIGTERM"|"SIGINT"|null,
 operationError:ErrorRecord|null,cleanupError:ErrorRecord|null,
 cleanupErrors:ErrorRecord[],
 child:null|{
  pid:number,pgid:number,commandKind:"LOCAL"|"OWNED_PROCESS",
  exitCode:number|null,exitSignal:number|null,
  observedExitAt:string|null,reaped:boolean,reapedAt:string|null,
  signalsSent:[{signal:"SIGTERM"|"SIGKILL",at:string}],
  stdoutPath:string,stderrPath:string
 },
 childResultPath:string|null,evidenceCopiedAt:string|null,
 rootCleanup:{root:string,allocated:boolean,removed:boolean,
  startedAt:string,completedAt:string,error:ErrorRecord|null,
  remover:null|{pid:number,exitCode:number|null,exitSignal:number|null,
                reaped:boolean,reapedAt:string|null}},
 completedAt:string
}
```

observedExitAt is observation time,not kernel exit inference. reaped:true requires
successful wait/communicate. Signalled exit: exitCode:null,numeric exitSignal.
Normal: exitCode0,exitSignalnull,reaped,preserved evidence,allocated/removed root,
no failures,child.completedAt≤observedExitAt≤reapedAt≤evidenceCopiedAt≤rootCleanup.completedAt.

Every registered child enters finalization even after parser/marker/evidence/operation
error. Stop only owned PGID,TERM→KILL within remaining time,reap before root deletion.
Preserve original operation error after additional cleanup failure. SIGTERM/SIGINT
produce structured interrupted outcomes and launcher exit143/130. Repeated signals
never bypass finalization. Child120/native480/full510/scope10 seconds retained;
termination/reap reserve fits inside total.

## Actual callable boundary

Use the same owned-launcher operation for normal cases and regressions:

```python
run_case(evidence: Path, case: str, parent_deadline: float, remaining_cases: int,
         *, owned_root: Path | None = None,
         child_argv: list[str] | None = None) -> dict[str, object]
```

Default child is genuine LOCAL runner. owned_root transfers cleanup ownership of a
real test-created temp root. child_argv selects a real owned process for supervision
probes without SDK imports. Return/persist structured outcomes including expected
regression failures; CLI orchestration fails unexpected outcomes. Count actually
spawned case children,not remover workers. Persist spawn checkpoint {case,pid,pgid,at}
outside root.

Required real regressions:
1. Setup collision: real root with <root>/LOCAL_SUCCESS a regular file. Call run_case;
   child_argv is owned Python command that would write an external sentinel. Require
   setup failure,no sentinel,childrenStarted0,childnull,root removed,surviving record.
2. Simultaneous failures: same collision with expired cleanup deadline. Require
   nonnull operation error,separate cleanup deadline error,zero children,allocated
   retained root. Fresh bounded cleanup afterward. No required ordering between
   already-invalid setup/deadline conditions.
3. Retain real normal deletion/prior-cleanup-error and never-allocated/expired-deadline
   regressions using actual finalizer; no weakened assertions.
4. SIGTERM and SIGINT separately: owned Python harness calls run_case with real
   Python child publishing PID/readiness then waiting. After actual spawn/readiness,
   signal harness only. Require bounded child-group termination/reap,removed root,
   surviving records,harness exit143/130. No SDK/synthetic scope markers. Each probe
   operation deadline10s,external controller bound15s.

## Readiness stage receipts

Every stage writes immutable receipt BEFORE asserting:

```text
{stage:string,attempt:number,inputHashes:{string:string},
 startedAt:string,completedAt:string,argv:string[]|null,
 exitCode:number|null,exitSignal:number|null,timedOut:boolean,
 stdout:string,stderr:string,verdict:"PASS"|"FAIL"}
```

In-process stages argv/exitCode null and actual result/diagnostic retained. Stages:
Python parse,Bun TS parse,cleanup/execution-boundary regressions,finite route cases,
hash/link binding. Strict typing has actual command receipt. No PASS manifest after
failed/missing/stale stage. No target/network proof in host-safe check; fresh raw
isolation proof only in run before target. Immutable readiness/runtime remain separate.
No new generic capture framework. Coordinator runs all gates after corrections-complete.
