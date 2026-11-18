# Public XAI migration operation contract v1 + operational v1a

Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. Named missingN: actual activation
rewrites stored legacy credentials; generic persistence is insufficient. One owned
case XAI_MIGRATION_PERSIST, no OAuth login/resolve/model/cloud/browser/HTTPreceiver.

## Public imports and operations

import type { ServerOptions } from "@opencode/server/options"
import { createEmbeddedRoutes } from "@opencode/server/routes"
import { Credential } from "@opencode/core/credential"
import { Integration } from "@opencode/core/integration"
import { Location } from "@opencode/core/location"
import { LocationServiceMap } from "@opencode/core/location-service-map"
import { Plugin } from "@opencode/core/plugin"
import { AbsolutePath } from "@opencode/schema/schema"
import { Effect, Layer } from "effect"
import { HttpServer } from "effect/unstable/http"
import { file, write } from "bun"

These document public bindings; load heavy runtime modules AFTER ownedsetup. No renamed/
star imports/any/casts. Public Credential.Service operations:
create({integrationID,value,label}) -> Effect<Credential.Info>
all() -> Effect<Credential.Info[]>
list(integrationID) -> Effect<Credential.Info[]>
get(id) -> Effect<Credential.Info|undefined>
Use Credential.OAuth.make / Credential.Key.make, Integration.ID.make/MethodID.make.

## Owned setup

Fresh ownedroot; previously nonexistent absolute file <root>/XAI_MIGRATION_PERSIST/migration.db.
Same path for both graphs. Owned config directory/file and cwd all absolute, createbeforegraph.
const options = {
 database:{path:databasePath},models:{fetch:false,snapshot:true},
 config:{directory:configDir,file:configFile,project:false},
 fs:{filewatcher:false,fff:false},
} satisfies ServerOptions
const ownedCwd = `${caseRoot}/cwd`
const ref = Location.Ref.make({directory:AbsolutePath.make(ownedCwd)})
Application Layer = createEmbeddedRoutes(options).pipe(Layer.provide(HttpServer.layerServices)).
Use actual scoped Layer disposal; independently call constructor again forgraphB.

Create5records in this order using globalCredential before requesting any Location:
legacyA: integration xai,label A legacy, OAuth/browser,access LEGACY_A_ACCESS,
refresh LEGACY_A_REFRESH,expires1234567890000,
metadata {marker:"A",nested:{keep:true},items:["x","y"]}.
legacyB: xai,label B legacy,OAuth/browser,access LEGACY_B_ACCESS,
refresh LEGACY_B_REFRESH,expires0,metadata {marker:"B"}.
deviceControl: xai,label Device control,OAuth/device,access DEVICE_ACCESS,
refresh DEVICE_REFRESH,expires4102444800000,metadata {marker:"DEVICE"}.
keyControl: xai,label Key control,key MIG_KEY,
configuration {account:"OWNED_ACCOUNT"},metadata {marker:"KEY"}.
otherControl: owned-control,label Other control,OAuth/browser,access OTHER_ACCESS,
refresh OTHER_REFRESH,expires2222222222222,metadata {marker:"OTHER"}.
owned-control is synthetic credential integrationID, no provider/plugin registered.
Generated IDs from returnedpublicrecords; save all seeds/beforeActivation and XAI order.

## Graph A, activation and exact oracle

Global program gets Credential.Service, creates/reads seeds FIRST. Then:
const locations = yield* LocationServiceMap.Service
return yield* locationProgram.pipe(Effect.provide(locations.get(ref)))
locations.get(ref) returns Layer, NOT Effect. locationProgram awaits Plugin.awaitActivation,
reads all/list credentials and Integration.Service:
integration.get(Integration.ID.make("xai"))
integration.connection.active(Integration.ID.make("xai"))
Current OAuth method IDs exactly ["device"]. Active credential keyControl ID,type
credential,method key. No second current browserlogin method.
Only legacyA/B value.methodID browser→device changes; complete other publicfields equal.
All3controls deeplyequal, exactly5IDs/no additions/deletions, XAI listIDorder unchanged.

CloseGraphA completely. GraphB fresh independently constructedapplication same fileDB,
read globalCredential only, noLocation/noPluginactivation. Reopenedrecords equal
postactivation, IDorder samepreactivation. CloseGraphB completely. No expiry adjustment,
refresh or removal expected. Compare bygeneratedID, independentJSONkeyorder.

## Markers and result

Persist case/result.json,migration.lifecycle.jsonl,readback.lifecycle.jsonl.
Each lifecycle exactly before/after pair with {event,at:<UTC ISO Z>,pid:<childPID>}.
events before-app-disposal / after-app-disposal. Migration start finalizer INSIDE
Location provision BEFORE Location/application disposal. Start marker in ensuring whose
fallible markerwrite is consumed via Effect.result, errors recorded, returnsvoid.
End ONLY after graph fullyscoped Effect.exit settles. Do not manufacture afterfailure.
GraphB analogous actualglobalapplication disposal. Save snapshots beforeassertions,
operation/cleanup errors independently. ErrorRecord {stage,name,message,code:string|null},
no privatecauses/stacks. Result shape:
{
 schemaVersion:1,kind:"XAI_BROWSER_MIGRATION",case:"XAI_MIGRATION_PERSIST",pid:positiveInteger,
 databasePath:absoluteString,seeds:[{name,record:Credential.Info}][5],
 snapshots:{beforeActivation:Credential.Info[],afterActivation:Credential.Info[],afterReopen:Credential.Info[]},
 xaiOrder:{before:string[],after:string[],reopened:string[]},
 activeAfterActivation:{type:"credential",id,label,method:"key"}|null,oauthMethodIDs:string[],
 graphs:[{name:"migration"|"readback",startedAt,completedAt,exit:"Success"|"Failure"}],
 operationError:ErrorRecord|null,cleanupError:ErrorRecord|null,cleanupErrors:ErrorRecord[],
 completedAt:<UTC ISO Z>
}

## Accepted public supervision APIs (hash before ordinary documented import/call)

LOCAL /home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py
SHA46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460
proof(evidence),run_case(evidence,case,parent_deadline,remaining_cases,*,owned_root=None,child_argv=None),
supervised_cleanup(root,deadline=None). Rootprefix /tmp/opencode-local-external-;
absolute Bun childargv,remaining_cases1. Retain actualonechild exit/reap/remover/errors,
stream/copiedresult presence and actualrootabsence. Never alter acceptedhelper.
EXTERNAL /home/btnt51/ai/opencode/rust/e2e/tests/external-initial/test_adapter.py
SHA77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c
load_driver(),watch_lifecycle(spawn_path,case,lifecycle,deadline,stop,failure_path=None),
validate_markers(watch). Start2watcherthreads BEFORE blockinglaunch, oneperlifecycle,
sharingactualspawnregistration/PID. Stop/join bothafterbase returns, persistcombined
watch evidence BEFORE validation, partialonfailure.
Console /home/btnt51/ai/opencode/rust/e2e/tests/opencode-device-lifecycle/launcher.py
SHAfa5f79a234820df63e9cedd18f696b5fecdc5835d25bf81d303a29da6fd3f045
public dispatch_parent_receipt(parent_path,watch_path,receipt_path). Ordinary dependency:
/home/btnt51/ai/opencode/rust/e2e/tests/opencode-device-lifecycle/console_oracle.py
SHAeec3c3e35ca6748b06fb528e27fd02c72d14b8dfa92997c477ea850adf11f181
Add acceptedConsole dir to Python importpath, loadlauncher via unique importlibmodule
name, no sourceinspection/introspection/globalpatching. Afterwatchjoin/persist, dispatch
BEFORE normalvalidation, propagateSIGTERM143/SIGINT130. DO NOT call OC01–06-specific
parentvalidator for migration. Own smallparentboundary check actualchronology:
result.completedAt<=observedExit<=childReaped<=evidenceCopied<=rootCleanup.startedAt
<=rootCleanup.completedAt<=remover.reapedAt<=parent.completedAt.
Do not rewrite timestamps. Reuse exacthash existinghelper regression receipts, no probes.
Combinedwatch {schemaVersion:1,case:"XAI_MIGRATION_PERSIST",watchers:{migration:Watch,
readback:Watch},completedAt:UTCISOZ}. Watch {startEpochMs:number|null,endEpochMs:number|null,
signalsSent:[{signal,at}],error:object|null,deadline?:number}. Retainhelper deadline
absoluteMONOTONIC unchanged. PASS eachactualpair<=10000ms/noerrors/signals. Dispatch
watchcontract existingreadableJSONobject, no particularlayout required. Then separately
validate_markers forbothwatchoutputs after normaldispatchreturns.

## Deadline and namespace protocol

Coordinator overallDeadline=time.monotonic()+90 BEFORE unshare; env XM_OVERALL_DEADLINE
and DR_HOST_NS_USER/DR_HOST_NS_MNT/DR_HOST_NS_PID/DR_HOST_NS_NET. No time namespace,
samekernelmonotonicclock. Parent --run validates finitefuturedeadline; --check no deadline/
namespace required. workDeadline=min(callStart+75,overallDeadline-15), pass run_case,
remaining_cases1. Nativechild<=60s,2disposals<=10s; final15s stop/reap/rootcleanupreserve.
Coordinator externallysupervises SAMEoverallabsoluteclock includingnamespace setup,
not fresh90aftersetup; retainownedrootidentity/evidence BEFOREtarget forindependent
boundedcleanup ifneeded. Stopoverdue/escalate/reap/cleanup withinremainingtime;
failed/incompletecleanup neverPASS. Reuseacceptedproof and persist rawnamespace/IPv4/
IPv6 evidence BEFOREvalidation; neveralterhostnetworking. No HTTPreceiver needed.

## Exact standalone strict setup

Own node_modules symlinks (entry must itselfbesymlink, targetexists/resolvedexact):
@opencode/server -> /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server
@opencode/core -> /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/core
@opencode/schema -> /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/schema
effect -> /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/effect
@types/bun -> /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/server/node_modules/@types/bun
Onlyownedscaffoldentries, no installs/storewrites. package.json private/type module/name
xai-browser-migration-owned-tests, scripts.typecheck:
bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json
TSconfig compilerOptions strict/noEmit/skipLibCheck true,target ESNext,module Preserve,
moduleResolution Bundler,types["bun"],lib["ESNext","DOM","DOM.Iterable"],include["runner.ts"].
Run bun run typecheck from rust/e2e/tests/xai-browser-migration/, neverroot/directtsc.
Own --check --attempt N host-safe ownPython/Bun parsing/strict/helperhash/readiness;
--run --attempt N requires matching immutable readiness then freshnamespaceproof.
Coordinator reserve BEFORE gates. First failedrequiredgate STOP preservesrawoutputs/
proof/partialrecords/cleanup independently. No genericcaptureframework/newbehaviorcase.
