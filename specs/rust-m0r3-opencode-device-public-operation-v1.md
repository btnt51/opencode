# Public Console operation v1 — OC01–OC06

Read v1a serialization/strict and v1b deadline/receipt supplements. All paths absolute.
Create owned cwd/home/config/data/cache/state/tmp/bin/logs/repos and empty config before
Original value imports/construction. Type-only imports may be static; load heavy named
exports dynamically after setup. No namespace/aliased imports, unsafe casts or any.

## Public application APIs

Named exports: createEmbeddedRoutes from @opencode/server/routes; type ServerOptions
from @opencode/server/options; Credential, Integration, Location, LocationServiceMap,
Plugin from respective @opencode/core/credential,integration,location,location-service-map,
plugin; AbsolutePath from @opencode/schema/schema; Effect/Layer from effect;
HttpServer from effect/unstable/http; serve/file/write from bun; connect from node:net.

```ts
const options = {
  database: { path: ":memory:" }, models: { fetch: false, snapshot: true },
  config: { directory: configDir, file: configFile, project: false },
  fs: { filewatcher: false, fff: false },
} satisfies ServerOptions
const application = createEmbeddedRoutes(options).pipe(Layer.provide(HttpServer.layerServices))
const ref = Location.Ref.make({directory: AbsolutePath.make(ownedCwd)})
```
Inside Effect.gen: bind LocationServiceMap.Service, provide locations.get(ref) to inner
case; inside it yield Plugin.awaitActivation then named Integration.Service/Credential.Service.
Provide application outside and actually Effect.scoped. Scope-start finalizer is INSIDE
both provided layers. End marker only after fully scoped Effect.exit/runPromise settlement.
Use v1a never-error finalizer; no await inside plain generator, no fabricated markers.

Public Effects:
```text
integrationID=Integration.ID.make("opencode"); methodID=Integration.MethodID.make("device")
integration.oauth.connect({integrationID,methodID,answer:{server:origin},label:"OC owned"})
integration.oauth.status({integrationID,attemptID})
integration.oauth.cancel({integrationID,attemptID})
integration.connection.active(integrationID)
integration.connection.resolve(connection)
credentials.list(integrationID); credentials.get(credentialID)
credentials.update(credentialID,{value})
```
Effect.result Success.success/Failure.failure. Attempt has attemptID,url,instructions,
mode:auto|code,time:{created,expires}. Use attempt.url; expect nonemptyID, auto, exact
verificationURL, instructions Enter code: OC_USER, finiteexpires>created.
Status discriminant is status: pending|complete|expired with time, or failed with message/time.
Poll25ms≤10s; pending need not be observed. Register guaranteedcancel immediately after
successfulconnect. Resolve returns Credential.Value|undefined, not Credential.Info wrapper.
Narrow saved.value.type===oauth, then expire with
Credential.OAuth.make({...saved.value,expires:0}); update and readback0 before one resolve.

## Owned receiver/responses

serve({hostname:"127.0.0.1",port:0,...}); validate numericport before cleanup. Origin
http://127.0.0.1:<port>. JSON Content-Type, unexpected routes/methods fail, no forwarding.
Device200: {device_code:OC_DEVICE,user_code:OC_USER,
verification_uri_complete:<origin>/verify?user_code=OC_USER,expires_in:60,interval:0}.
Token200: {access_token:OC_ACCESS_1,refresh_token:OC_REFRESH_1,expires_in:3600}.
User: {id:user-owned,email:owned@example.invalid}.
Orgs in order: [{id:org-z,name:Zulu},{id:org-a,name:Alpha}]. Config: {providers:{}}.
Refresh200: {access_token:OC_ACCESS_2,refresh_token:OC_REFRESH_2,expires_in:3600,org_id:org-r}.

All queries absent; compare semantic JSON. POST Content-Type JSON; all Accept JSON;
ordinary extra headers permitted.

| Request | Body/auth |
| --- | --- |
| POST /auth/device/code | {client_id:opencode-cli,supports_org_scope:true}; no Authorization |
| POST /auth/device/token device grant | {grant_type:urn:ietf:params:oauth:grant-type:device_code,device_code:OC_DEVICE,client_id:opencode-cli}; no Authorization |
| GET /api/user and /api/orgs | Bearer OC_ACCESS_1 |
| GET /api/v2/config | Bearer OC_ACCESS_1 and x-org-id:org-a |
| POST /auth/device/token refresh | {grant_type:refresh_token,refresh_token:OC_REFRESH_1,client_id:opencode-cli}; no Authorization |

OC01 firstgrant200{error:authorization_pending},secondnormal; login/config, validresolve,
expiry/refreshsuccess:7requests. OC02 device500{error:owned-device-failure}, beginFailure
_tag Integration.Authorization:1. OC03 grant200{error:access_denied}, failedmessage
Device authorization failed: access_denied:2. OC04 tokenaddsorg_id:org-missing, user/org
normal, failedmessage OpenCode organization not found: org-missing:4. OC05 normal
login(no pending),refresh500{error:owned-refresh-failure}, resolveFailureIntegration.Authorization:6.
OC06 deviceverification_uri_complete javascript:owned, beginFailureIntegration.Authorization,
message Invalid device verification URL: expected HTTP(S):1. Total21. No HTTP500 message
assertions; never retry failedOC05resolve. No verificationURL fetch.

Order: code→grant; pending→success; grant success→user/org(parallelallowed)→config.
Await terminalsuccess AND firstconfig response completion before validresolve/expiry.
Validresolve adds0requests. Refresh addsno user/org/config. ErrorsOC02/03/04/06: no saved
credentials/no credential connection. Store inactive projection definedv1b.

After login exactly1Credential.Info, generatedID, integrationIDopencode,labelOC owned,
value{type:oauth,methodID:device,access:OC_ACCESS_1,refresh:OC_REFRESH_1,expires:integer,
metadata:{server:origin,accountID:user-owned,email:owned@example.invalid,orgID:org-a,orgName:Alpha}}.
Active credential connection {type:credential,id:savedID,label:OC owned,method:oauth}.
OC01 refresh returns/stores access2/refresh2/futureexpiry, sameID/label/method/connection;
metadataonlyorgID/orgName→org-r. OC05 exact expiredvalue/ID/label/connection retained,
no secondcredential. Explicit phase bounds in v1a.

## Records and cleanup

Under root/case: lifecycle.jsonl one before-app-disposal and one after-app-disposal,
{event,at:UTCISOZ,pid}. Start before BOTHlayerdisposals; end after actualsettlement.
result.json (v1a replaces opaque observations):
```text
schemaVersion:1,kind:OPENCODE_DEVICE,case,pid,attempt,statuses:[{observedAt,status}],
wire:[{sequence,receivedAt,method,url,headers:[[string,string]],bodyText,
 response:{status,headers:[[string,string]],bodyText,completedAt}}],
credentials:{afterLogin:array,afterExpiry:array,afterResolve:array},active,resolution,
phaseBounds,attemptCleanup,
receiver:{port,stopStartedAt,stoppedAt,refusal:{startedAt,observedAt,code}},
operationError:ErrorRecord|null,cleanupError:ErrorRecord|null,cleanupErrors:ErrorRecord[],
completedAt
```
ErrorRecord={stage,name,message,code:string|null}, no stacks/privatecauses. ISOtimestampsZ;
credential/attempt time epochms. Expected errors remain observations. Keep partial allocated
resource records. Persist wire/response before assertions/actions. After scopedsettlement,
stopreceiver, realconnect127.0.0.1:port→ECONNREFUSED≤3s. Requiredorder scopeend≤stopstart
≤stopped≤refusalstart≤refusalobserved≤result.completedAt≤observedexit≤reap≤copy≤rootcleanup.
Cleanup runs independently after any failure; preserve original/cleanup errors.

## Accepted helper APIs

Hash verified normal importlib spec/module/exec loading allowed. No source reading,
function introspection, patchingglobals or dependency edits.
EXTERNAL /home/btnt51/ai/opencode/rust/e2e/tests/external-initial/test_adapter.py
SHA77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c.
```text
load_driver()->acceptedLocalModule
watch_lifecycle(spawn_path:Path,case:str,lifecycle:Path,deadline:float,
 stop:threading.Event,failure_path:Path|None=None)->dict
validate_markers(watch:dict)->None
validate_parent(case:str,parent_path:Path,owned_root:Path,
 copied_result_completed_at:str|None=None)->dict
```
Watcher validates actualregisteredPID/PGID, markers/duplicates/order/10s and signals owned
PGID on failure. Returns startEpochMs/endEpochMs/signalsSent/error, optional monotonicdeadline.
Parentvalidator checks normal OWNED_PROCESS exit/reap/copy/streams/root/order, NOT Console.
Pass copiedresult.completedAt; independently validate Consolecontents/markers.
Never call EXTERNAL case-specific run_case/validate_result.

LOCAL /home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py
SHA46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460.
proof(evidence:Path)->dict;
run_case(evidence,case,parent_deadline,remaining_cases,*,owned_root=None,child_argv=None)->dict;
supervised_cleanup(root:Path,deadline:float|None=None)->dict.
Allocate /tmp/opencode-local-external- roots. Watch concurrently BEFORE blockingbasecall;
wait actualcase.spawn.json, neverprewrite. remaining_cases1, deadline min(callStart56.25,
nativeDeadline,overallDeadline) boundschild≤45. Native270/overall300 and earlierwins.
Stop/join watcher in guaranteedfinalization; base owns signals/reap. ReceivedSIGTERM/SIGINT
endsrun143/130; do notreplacehandlers. ParentchildResultPath null expected, readcopied
case.evidence/result.json. Runproof oncebeforetarget; DR_HOST_NS_* supplied.

Reuse unchanged3probe evidence specs/evidence/rust-m0r2-external-initial/adapter-regression8.json
SHA091f4c6d011fc366930e92a65e4b29f572584adb931624c120ae305adf4d55fc.
Do not claim newprobe execution. No new genericframework. Six nativecases validate thin
Console result integration. --check owns PythonAST/BunTranspilerparse without execution,
strictreceipt/helper/probe/hashbinding/readiness; --run matchingPASS/freshnamespaceproof.
Onlyloopback127/8,::1/128; retainraw explicitIPv4/6proof beforevalidation. Cleanchildenv
viaaccepteddriver; no HOME/CODEX_HOMEassignment/usersecrets/proxies/envfiles. --no-env-file
for Bun target; allchildpathsabsolute, nohostfallback/install/storewrites.
