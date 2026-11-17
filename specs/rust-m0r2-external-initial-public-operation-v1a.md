# Public consumption/evidence appendix v1a — EX01–06

Twelve cases/fiveinitialcontexts unchanged. This adds no LOCAL edits/framework.

## Frozen reusable API

Absolute dependency /home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py,
SHA256 46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460.
Normal API loading is permitted,not implementation inspection:

```python
spec = importlib.util.spec_from_file_location("accepted_local_driver", absolute_driver_path)
if spec is None or spec.loader is None:
    raise RuntimeError("accepted driver unavailable")
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)
```

Import only defines API; no LOCAL main/Original. Integrity byte hashing permitted;
never decode/print source,inspect function bodies or alter attributes/globals.
Allowedcalls:

```python
driver.proof(evidence: Path) -> dict
driver.lifecycle_times(path: Path, child_pid: int, complete=False)
driver.run_case(evidence: Path, case: str, parent_deadline: float, remaining_cases: int,
                *, owned_root: Path | None = None, child_argv: list[str] | None = None) -> dict
driver.supervised_cleanup(root: Path, deadline: float | None = None) -> dict
```

Reuse metadata authorities (do not open/copy regression source):
- specs/rust-m0r2-local-discovery-qualification.json SHA08c9e35f367d1de4476341cc7093f5fc416e48fda67ee5ea2c390f5663fac916
- specs/evidence/rust-m0r2-local-discovery/cleanup-regression6.json SHA43df778784314b8398c20f95faede513b7fe537b241c8d6847d9a3b0b9a24641
- test_cleanup.py identity SHA73c4ac159b61be9a763b2d8ae9cd393b21883cb4776806b2e5bb2703ff6cf55c.

Basecleanup proof reused onlyexactbindings; newwatchdog/adapter require ownprobes.
LOCAL CLI/readiness/strict do NOT qualify EXTERNAL.

## Invocation and environment

Fresh root tempfile.mkdtemp(prefix="opencode-local-external-",dir="/tmp"). Absolute
child argv /home/btnt51/.bun/bin/bun --no-env-file run <absolute-runner.ts> <case>.
Driver CWD is LOCAL directory. All config/location/module/output paths absolute.
Child env contains PATH,OPENCODE_TEST_ROOT=<root>,XDG_DATA/CACHE/STATE/CONFIG_HOME,
TMPDIR,OPENCODE_TEST_HOME under<root>/<case> directories. No extra EXTERNAL envvars;
inputs viaargv/ownedfiles. No HOME/CODEX_HOME overrides/usersecrets.

Call remaining_cases=1,callDeadline=min(overallDeadline,callStartMonotonic+75s).
Existingdriver formula limits child60s and reservescleanup15s. Total childbudgets720,
overall750seconds establishedbefore runtimeproof; earlierlimitswin. Stopnextcase
on signal/error/insufficienttime. driver.proof onceinprivate namespace beforetargets,
coordinator supplies DR_HOST_NS_USER/MNT/PID/NET. Rawproof beforevalidation.

## Live watchdog

Whilemainthread blocks inrun_case,watch concurrently:
<root>/<case>/lifecycle.jsonl. Records:

```json
{"event":"before-app-disposal","at":"<UTC ISO ending Z>","pid":123}
{"event":"after-app-disposal","at":"<UTC ISO ending Z>","pid":123}
```

Identity isassignedpath+CLIcase+registeredPID,no caseID field. Spawn checkpoint
<evidence>/<case>.spawn.json is{case,pid,pgid,at}; requirematchingcase,positivePID,
PGID=PID. ConsumecompleteJSONrecords. lifecycle_times returnsUTCepochmilliseconds.
Retainfirstvalidstart,neverextendbyreread. Onstartobservation sampleparentwall+mono:
remaining=max(0,(startEpochMs+10000-observedWallEpochMs)/1000),
deadline=observedMonotonic+remaining,earliercall/overallwins. One matchingpair with
start≤end≤start+10000. Invalidmarkers/timeout: recordfailure BEFORE signalling only
registeredownedPGID TERM;KILL ifstillactiveafter≤1s. Recordwatchdogsignals separately;
basedriver performsreap. Cancel/boundedjoinwatchdog before nextcase. Finalretained
pair/resultvalidation afterreturn; postexitcheckalone isnotlivebound. Missingpairfails.

Baseoutputpaths <evidence>/<case>.spawn.json,.parent.json,.stdout.txt,.stderr.txt,
<case>.evidence/. Rawstdout/stderrlogs private; publicverifier reads structuredrecords.
OWNED_PROCESS has childResultPath:null; ownadapter reads copiedresult atknownpath.

## Child result and resources

Write<root>/<case>/result.json beforeexit on success AND unexpectedfailure:

```text
{schemaVersion:1,kind:"EXTERNAL",case:string,pid:number,outcome:object|null,
 countersFile:"factory-counters.json"|null,resources:Resource[],
 operationError:ErrorRecord|null,cleanupError:ErrorRecord|null,
 cleanupErrors:ErrorRecord[],completedAt:string}
ErrorRecord={stage:string,name:string,message:string,code:string|null}
Resource={name:"oauth-callback",port:number,redirectURI:string,
 probe404:{startedAt:string,observedAt:string,status:404},
 cancelStartedAt:string,cancelledAt:string,
 refusal:{startedAt:string,observedAt:string,code:string|null,error:ErrorRecord|null}}
```

Allat/*At UTCISOendingZ. No stacks/privatecauses; string-narrow unknowncodes.
SDKcases resources:[],OAuth exactly1 callback. 404 precedescancel;cancelcompletion
precedesrealrefusalECONNREFUSED/errornull;allbeforegraphdisposalstart. No invented
app/fixtureports. Actualallocatedresources cleaned evenunexpectedfailure; nullonly
whenneverallocated. Preserveprimaryandfirst/allcleanupfailures.

SDKsuccessoutcome {_tag:"Success",provider:string,modelId:string,specificationVersion:"v3"}.
Expectedfailure {_tag:"Failure",error:{_tag:"AISDK.InitError",providerID:"external-owned"}}.
Effect.result Failureprojection reads outcome.failure._tag and direct.providerID string;
no cause/stack. OAuthsuccessretainsnonemptyattemptID,modeauto,authorizationURL and
parsedredirectURI. Fullcasevalues inoperationv1.

Requirebaseparent onechild,exit0/noexitsignal,actualreap,nooperation/cleanuperrors,
evidencecopied,allocatedrootremoved. Validateownchildidentity/scope/outcome/counters/
resources/errorsindependently; LOCALtwoportvalidator inapplicable.

Persist<case>.external.json BEFORE asserting:

```text
{schemaVersion:1,case:string,baseParentPath:string,childResultPath:string,
 watchdog:{startEpochMs:number|null,endEpochMs:number|null,
 signalsSent:[{signal:"SIGTERM"|"SIGKILL",at:string}],error:ErrorRecord|null},
 validationError:ErrorRecord|null,verdict:"PASS"|"FAIL",completedAt:string}
```

HonorbaseSIGTERM/SIGINT,stopremainingcases,return143/130. Base/adaptererrorsseparate.

## Actual factory counters

Sixfactory/dispatchcases initialize<root>/<case>/factory-counters.json:

```json
{"schemaVersion":1,"moduleEvaluations":0,"factoryCalls":0,"languageCalls":0,"modelCalls":0,"receivedOptions":[],"modelIDs":[]}
```

Ownedprovider.mjs uses siblingnew URL("./factory-counters.json",import.meta.url),
realownedfileI/O records actualevaluation/factory/languageModel invocation. Noextra
env/globalpatches. Existingmodules provider.mjs,missingcase absentmissing-provider.mjs;
unsupporteddispatch plainexistingURLwithoutaisdk:prefix. Expectedfinalcounts:

| Case | eval/factory/language | receivedOptions / modelIDs |
| --- | --- | --- |
| FACTORY_OK | 1/1/1 | [{name:"external-owned",marker:"EXTERNAL_MARKER"}] / ["external-model"] |
| FACTORY_NO_EXPORT | 1/0/0 | [] / [] |
| FACTORY_NONCALLABLE | 1/0/0 | [] / [] |
| FACTORY_MISSING_MODULE | 0/0/0 | [] / [] |
| FACTORY_THROWS | 1/1/0 | [{name:"external-owned",marker:"EXTERNAL_MARKER"}] / [] |
| DISPATCH_UNSUPPORTED | 0/0/0 | [] / [] |

modelCalls always0. ActualcreateOwned returnsSDK.languageModel;generation/streaming
methods record+fail ifcalled. Negativeexports asoperationv1. FixtureJSparsedwithout
executioninreadiness,thenactualownedmoduleimportedthroughgenuineapplicationdispatch.

## Readiness and UNIT_PROBE controllers

Ownreadiness bindsrunner/package/tsconfig/launcher/probefiles,links,driverhash/reuse
receipt. Every stage immutable stdout/stderr/exit/verdict/start/end/hashes BEFORE
assertion. Stages Pythonparse,BunTS+ownedJSparse,freshstrict,newadapterprobes,hash/link.
Hostsafe --check neverimportsOriginal/inspectsnetwork. Runtimefreshnamespaceproof
onlyaftercurrentmatchingPASS;immutablereadiness/runtime separated. CLIattempt1.

Three realownedPython probes,freshcontrollers,kind:"UNIT_PROBE",NOT SDK/providerN:
1. Validmarkers/result,noresources ->adapterPASS.
2. Startmarkeronly,childignoresTERM ->live10s watchdog recordsfailure+escalation,
   basereapsandremovesroot.
3. Validpair/exit0,malformedresult ->adapterFAIL,retaineddiagnostic,normalcleanup.
Eachcontroller externalbound25s. ExpectedprobeFAIL acceptedonlybyprobe-mode oracle,
nevercountedamong12providercases. NoSDK/clock/FSmocks. BaseLocal7regressionproof
reusedunchanged;newadapterpathsneedtheseactualprobes. Allsource/composedlimits retained.
