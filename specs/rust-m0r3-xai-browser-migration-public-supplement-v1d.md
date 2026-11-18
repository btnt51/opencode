# Public helper operation supplement v1d — XM01–06 unchanged

Use this complete public directory/receipt API; do not read acceptedhelper source or
call undocumentedinternals. One childcase XAI_MIGRATION_PERSIST, two actualgraphs;
migrationresult oracle independent from processsupervision. FILEDB witnessv1c retained.

## Paths and loading

Allhelperpath args pathlib.Path. --run --evidence <absolute-directory> identifies actual
runtime evidence directory E; --check uses SEPARATE immutable readiness directory.
Coordinator precreatesownedroot R from XM_OWNED_ROOT, prefix /tmp/opencode-local-external-.
Before run_case: R owned/exists, R/XAI_MIGRATION_PERSIST doesNOTexist, Eexists, output
filenames donotexist. Driver createscase/stdsubdirs. Childuses OPENCODE_TEST_ROOT.
Hashverified ordinaryimportlibloads publicfunctions only. Console dir onnormalimportpath
forconsole_oracle dependency; neverpatchhelperglobals.

## A. Namespace proof

base.proof(evidence:Path)->dict[str,object]. Insideisolatednamespace beforetarget:
proof_record=base.proof(E). Writes E/namespace-route-raw.json BEFOREvalidation; retain
rawevenifraises. Successfulreturn caller savesimmutably E/proof.json. Returnpointers:
/at UTCISO,/pid positiveint,/pid1 privatePIDnsidentitystring,
/ns_user,/ns_mnt,/ns_pid,/ns_net namespaceidentitystrings,
/link_address_acceptance true,/route_acceptance true,
/raw/links,/raw/addresses4,/raw/addresses6,/raw/routes4,/raw/routes6.
Eachrawcommand {argv:string[],returncode:0,stdout:string,stderr:string}.
All4namespaceIDs differ suppliedDR_HOST_NS_*; ns_pid==pid1. Acceptedproof enforces
loopback-onlyinterfaces/addresses/routes. No weakening/hostnetworkchanges.
Ifraises retainraw+sanitizedfailedstage, startZERO targetchildren.

## B. Watch then launch

external.watch_lifecycle(spawn_path:Path,case:str,lifecycle:Path,deadline:float,
stop:threading.Event,failure_path:Path|None=None)->dict.
external.validate_markers(watch:dict)->None.
base.run_case(evidence:Path,case:str,parent_deadline:float,remaining_cases:int,*,
owned_root:Path|None=None,child_argv:list[str]|None=None)->dict[str,object].
case="XAI_MIGRATION_PERSIST"; spawn=E/"XAI_MIGRATION_PERSIST.spawn.json".
Start2watcherthreads BEFORE blockingbasecall, sameactualspawn/case/workDeadline:
migration lifecycle=R/case/"migration.lifecycle.jsonl",
failure_path=E/"migration.watchdog-failure.json";
readback lifecycle=R/case/"readback.lifecycle.jsonl",
failure_path=E/"readback.watchdog-failure.json".
WaitforrealPIDregistration, NEVERprewritePID.
parent=base.run_case(E,case,workDeadline,1,owned_root=R,child_argv=[
"/home/btnt51/.bun/bin/bun","--no-env-file","run","<absolute owned runner.ts>",case]).
No additionalchildenv bindings supported. Actualspawnfile above:
{case,pid:positiveint,pgid:<samePID>,at:<UTCISO>}.
Normally returns SAMEobject persisted E/XAI_MIGRATION_PERSIST.parent.json.
Infraexceptions mayraise; preserveavailableevidence/performboundedownedcleanup,
neverassume failedsetup returnedcompleteparent.

## C. Finalize watchers, dispatch before validation

Guaranteedfinalization: setstop,joinbothwithinremainingdeadline,persistbothpartialoutputs:
E/XAI_MIGRATION_PERSIST.watch.json
{schemaVersion:1,case:"XAI_MIGRATION_PERSIST",watchers:{migration:Watch,readback:Watch},
completedAt:<UTCISO>}.
Watch {startEpochMs,endEpochMs,signalsSent,error,deadline?}, previousv1a shape.
Retainlauncherwatcherrors, neverreplacewithemptysuccess. Still-alivethread isfailure.
Then console.dispatch_parent_receipt(E/"XAI_MIGRATION_PERSIST.parent.json",
E/"XAI_MIGRATION_PERSIST.watch.json",E/"XAI_MIGRATION_PERSIST.dispatch.json").
Readableparent/watchobjects, writesreceipt/propagatesTERM143/INT130; BEFOREnormalvalidation.
Normalreturn: validate_markers EACHwatch, actualerrorfreecompletepair<=10000ms/nosignals.

## D. Copied child evidence

OWNED_PROCESS /childResultPath null isEXPECTED, notmissingevidence.
Actualcopieddir E/XAI_MIGRATION_PERSIST.evidence/ MUSTcontain result.json,
migration.lifecycle.jsonl,readback.lifecycle.jsonl,migration.db. Readcopiedresult.json
andvalidatefullXM oracle, notEXTERNAL/Consolecasevalidator. Streams:
E/XAI_MIGRATION_PERSIST.stdout.txt and E/XAI_MIGRATION_PERSIST.stderr.txt.

## E. Exact parent PASS pointers

/schemaVersion1,/case XAI_MIGRATION_PERSIST,/childrenStarted1,
/receivedSignal null,/operationError null,/cleanupError null,/cleanupErrors[],
/childResultPath null.
/child/pid positiveint,/child/pgid samePID,/child/commandKind OWNED_PROCESS,
/child/exitCode0,/child/exitSignal null,/child/reaped true,/child/signalsSent[],
/child/observedExitAt UTCISO,/child/reapedAt UTCISO,
/child/stdoutPath and /child/stderrPath exactstreampathsabove.
/evidenceCopiedAt UTCISO,
/rootCleanup/root str(R),/rootCleanup/allocated true,/rootCleanup/removed true,
/rootCleanup/error null,/rootCleanup/startedAt UTCISO,/rootCleanup/completedAt UTCISO,
/rootCleanup/remover/pid positiveint,/rootCleanup/remover/exitCode0,
/rootCleanup/remover/exitSignal null,/rootCleanup/remover/reaped true,
/rootCleanup/remover/reapedAt UTCISO,/completedAt UTCISO.
RequireR ACTUALLYabsent INCLUDINGsymlinkabsence, streams/copiedevidence actuallypresent.
Timestampchronology exact(no clamping/rewriting):
copiedResult.completedAt<=child.observedExitAt<=child.reapedAt<=evidenceCopiedAt
<=rootCleanup.startedAt<=rootCleanup.completedAt<=rootCleanup.remover.reapedAt
<=parent.completedAt. Removertimestamps reporting samplesAFTERactualreap.

## F. Independent knownroot cleanup

base.supervised_cleanup(root:Path,deadline:float|None=None)->dict[str,object].
KnownownedrootONLY, absolutemonotonicdeadline; persistreturnBEFOREassertoutcome.
Normalallocatedroot {root:str(R),allocated:true,removed:true,elapsed_seconds:number,
cleanup_error:null,startedAt:UTCISO,completedAt:UTCISO,
remover:{pid:positiveint,exitCode:0,exitSignal:null,reaped:true,reapedAt:UTCISO},
removerStderr:string}. Additionalfailurediagnosticsmayexist.
Alreadyabsent/unallocated: allocatedfalse,removedfalse,removernull; don'tclaimnewremoval,
independentlyconfirmactualabsence. STANDALONE cleanup_error versusPARENT rootCleanup.error.
Preserveearlieroperationerrors independently.

## G. FILEDB witness

databaseFile:{path:<sameabsolute databasePath>,before:{observedAt,exists:false},
afterMigration:{observedAt,exists:true}|null,afterReadback:{observedAt,exists:true}|null}.
Publicfileexists beforeA/afterA fullydisposed/afterBfullydisposed; nullunreached.
No rawDBcontents; exactfreshgraphcredentialreadbackmandatory. No extra case/runtime/
framework/acceptedhelperedit introduced.
