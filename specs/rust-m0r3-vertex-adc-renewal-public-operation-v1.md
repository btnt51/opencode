# Public operation v1-final — ADC_RENEWAL

## Setup

Owned directory /home/btnt51/ai/opencode/rust/e2e/tests/vertex-adc-renewal/.
Public imports (named namespaces; no aliases/star/any/unsafe casts):
```ts
import { Effect, ConfigProvider } from "effect"
import { Headers } from "effect/unstable/http"
import { GoogleVertex } from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { serve, file, write } from "bun"
import { connect } from "node:net"
```
Owned import-only links node_modules/@opencode/ai ->
/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai;
node_modules/effect -> same baseline/packages/ai/node_modules/effect;
node_modules/@types/bun -> same baseline/packages/ai/node_modules/@types/bun.
Verify entries themselves symlinks and canonical existing targets; no install/store writes.
package.json private:true,type:module,name:vertex-adc-renewal-owned-tests,
scripts.typecheck="bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json".
tsconfig compilerOptions strict:true,noEmit:true,skipLibCheck:true,target:ESNext,
module:Preserve,moduleResolution:Bundler,types:[bun],lib:[ESNext,DOM,DOM.Iterable],
include:[runner.ts]. Strict command bun run typecheck from OWNED directory.

## Owned receiver/files

Real Bun serve127.0.0.1/port0; narrow captured port typeof number then integer1..65535.
Subject file exact ADC_SUBJECT, no newline. Credential JSON:
```json
{"type":"external_account","audience":"//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr","subject_token_type":"urn:ietf:params:oauth:token-type:jwt","token_url":"<origin>/sts","credential_source":{"file":"<absolute-owned-subject-path>","format":{"type":"text"}}}
```
Before facade construction set actual child process bindings AND identical ConfigProvider
map: GOOGLE_APPLICATION_CREDENTIALS=absolute owned JSON;
GCE_METADATA_HOST=127.0.0.1:<port>; METADATA_SERVER_DETECTION=assume-present.
Clean driver excludes inherited credentials/proxies/cloud overrides. HOME/APPDATA
absent; do not assign HOME/CODEX_HOME. Valid owned file prevents user-file fallback.

Only POST /sts/no query/form-urlencoded/no Authorization. Exactly6unique form keys
once each (compare decoded values; ordinary SDK headers permitted):
grant_type=urn:ietf:params:oauth:grant-type:token-exchange;
audience=//iam.googleapis.com/projects/123456/locations/global/workloadIdentityPools/dr/providers/dr;
requested_token_type=urn:ietf:params:oauth:token-type:access_token;
subject_token_type=urn:ietf:params:oauth:token-type:jwt;
subject_token=ADC_SUBJECT;
scope=https://www.googleapis.com/auth/cloud-platform.
Response1 HTTP200 JSON
{"access_token":"ADC_RENEW_1","token_type":"Bearer","expires_in":1,"issued_token_type":"urn:ietf:params:oauth:token-type:access_token"};
response2 tokenADC_RENEW_2/expires3600. Persist before assertions. Any extra request/
route fails; never forward traffic.

## Public apply operation

Construct exactly once:
```ts
const model = GoogleVertex.configure({project:"adc-renew-project",baseURL:origin,location:"us-central1"}).model("gemini-2.5-flash")
const auth = model.route.auth
const input: Auth.AuthInput = {request:{},method:"POST",url:`${origin}/probe`,body:"",headers:Headers.fromInput({authorization:"OLD","x-adc-keep":"KEEP"})}
```
Explicit project also configures ADC; no extra project env/JSON or discovery case.
One Effect.scoped program: auth.apply(input).pipe(Effect.result), record completion;
Effect.sleep("1100 millis"); require next start>=initial completion+1100ms;
same auth second apply, then same auth immediate third apply. Provide
ConfigProvider.ConfigProvider using ConfigProvider.fromEnv({env:bindings}).
Record model.route.auth===auth each time; never inspect SDK objects.
Success public record Object.fromEntries(Object.entries(outcome.success)). Expected
allSuccess headers token1/2/2 plus x-adc-keep KEEP, cumulative requests1/2/2.
Failure serializes public _tag/message/source string|null only, no cause/stack.
Start disposal marker via ensuring finalizer INSIDE scope; fallible write consumed
with Effect.result, returns void and records cleanup errors. End AFTER fully scoped
Effect.exit settles. No await in plain generators/generic generator return types.
Then stop receiver and real net.connect127port requires ECONNREFUSED<=3s.
Order scope-end<=stop<=refusal<=result-completion. Cleanup guaranteed on failure.

## Evidence schema

R/ADC_RENEWAL/result.json and lifecycle.jsonl. One real before-app-disposal/
after-app-disposal pair {event,at:UTC ISO Z,pid}. Result:
```text
{schemaVersion:1,kind:"VERTEX_ADC_RENEWAL",case:"ADC_RENEWAL",pid,
 sameAuthDefinition:[true,true,true],
 applications:[{name:"initial"|"renewed"|"cached",startedAtEpochMs,completedAtEpochMs,
 outcome:{_tag:"Success",headers:Record<string,string>}|
 {_tag:"Failure",error:{_tag,message,source:string|null}},requestsSoFar}][3],
 realWait:{startedAtEpochMs,completedAtEpochMs},
 requests:[{sequence,receivedAtEpochMs,method,path,query,headers:Record<string,string>,bodyText,
 response:{status,body,completedAtEpochMs}}][2],
 receiver:{port,stopStartedAt,stoppedAt,refusal:{startedAt,observedAt,code:"ECONNREFUSED"}},
 operationError:ErrorRecord|null,cleanupError:ErrorRecord|null,cleanupErrors:ErrorRecord[],completedAt:UTCZ}
ErrorRecord={stage,name,message,code:string|null}
```

## Accepted generic helper contract

Complete public helper API/schema:
/home/btnt51/ai/opencode/specs/rust-m0r3-xai-browser-migration-public-supplement-v1d.md.
Use generic parts substituting ADC_RENEWAL, no migration-specific oracle/validator.
LOCAL /home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py
SHA46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460.
EXTERNAL /home/btnt51/ai/opencode/rust/e2e/tests/external-initial/test_adapter.py
SHA77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c.
Console /home/btnt51/ai/opencode/rust/e2e/tests/opencode-device-lifecycle/launcher.py
SHAfa5f79a234820df63e9cedd18f696b5fecdc5835d25bf81d303a29da6fd3f045;
ordinary import dependency console_oracle.py in same dir
SHAeec3c3e35ca6748b06fb528e27fd02c72d14b8dfa92997c477ea850adf11f181.
Normal imports/calls only, no source/introspection/patching; Console directory on
ordinary Python import path for its dependency.

E existing absolute Path; R preexists prefix /tmp/opencode-local-external-;
R/ADC_RENEWAL MUST NOT preexist. proof(E) writes namespace-route-raw.json before
assertions; save returned successful object proof.json. Each raw command is ONE
dict {argv,returncode,stdout,stderr}, keys links/addresses4/addresses6/routes4/routes6,
returncode0. Returned proof adds true link_address_acceptance/route_acceptance.
Shared envelope metadata and raw maps equal; all4ns differ DR_HOST_NS_*; ns_pid=pid1.
Start watcher thread BEFORE run_case(E,"ADC_RENEWAL",workDeadline,1,owned_root=R,
child_argv=absoluteArgv). It watches E/ADC_RENEWAL.spawn.json and R/case/lifecycle.jsonl.
Driver copies case/removes R. Guaranteed stop/join/persist watcher wrapper
{schemaVersion:1,case:"ADC_RENEWAL",watcher:<helper-output>,completedAt} to
E/ADC_RENEWAL.watch.json, then dispatch_parent_receipt(parent_path,watch_path,receipt_path)
BEFORE normal validation. Preserve143/130; catch ordinary Exception, never BaseException.
Then validate_markers/helper watcher + copied child oracle + normal parent.
OWNED_PROCESS.childResultPath=null expected. Read actual copied
E/ADC_RENEWAL.evidence/result.json and copied lifecycle after root cleanup.
Normal parent onechild matchingpositivePID/PGID,commandKindOWNED_PROCESS,exit0/no signal/
reaped,no errors/signals,streams/evidence present,allocated root removed and actually
absent,successful reaped remover. Exact observed order:
result.completedAt<=observedExit<=childReaped<=evidenceCopied<=rootCleanup.startedAt
<=rootCleanup.completedAt<=remover.reapedAt<=parent.completedAt. Never rewrite timestamps.
Standalone cleanup field cleanup_error; parent rootCleanup.error. Already absent
allocatedfalse/removedfalse/removernull; verify absence without inventing removal.

## CLI/gates/clocks

--check --attempt N --evidence <existing absolute readiness directory>
--run --attempt N --evidence <existing absolute runtime directory> --readiness <absolute receipt>
Flags, not positional modes; separate immutable directories. Current parsedN drives names.
Coordinator precreatesR; parent-only AR_OWNED_ROOT and AR_OVERALL_DEADLINE=monotonic
start+60 BEFORE unshare. Child uses unchanged clean driver env/OPENCODE_TEST_ROOT.
Work deadline=min(callStart+37.5,overall-15); child<=30s/scope<=10s. External overall
supervision includes setup/cleanup; no time namespace.
Check explicitly Python AST/Bun.Transpiler parse without importing target, strict,
link/helper/input hashes. Persist stage stdout/stderr/exit/timestamps/input hashes
BEFORE assertions; readiness references positive receipts. Run needs matching
PASS/current readiness/fresh namespace proof. Normal return0 exits0, Exception1
sanitized primary message; SystemExit/signal dispatch not masked. First failed
required step STOP. No new framework/probes/cloud/model.
Prior initial-only authority /home/btnt51/ai/opencode/specs/rust-m0r2-vertex-adc-qualification.json
SHA30d4ca377c0424408e5a96db5bb519d6478256da2bc709e94d3adfd3ccb8bb76,
accepted7/runtime6 applicability/first-load reuse only, not renewal.
