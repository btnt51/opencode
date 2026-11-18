# Public operation v1 — BEDROCK_ROTATION

## Setup and imports

Owned directory /home/btnt51/ai/opencode/rust/e2e/tests/bedrock-credential-rotation/.
```ts
import { Effect, ConfigProvider } from "effect"
import { Headers } from "effect/unstable/http"
import { AmazonBedrock } from "@opencode/ai/providers"
import { Auth } from "@opencode/ai/route/auth"
import { serve, file, write } from "bun"
import { connect } from "node:net"
```
No aliases/star/any/casts. Owned import-only actual symlinks node_modules/@opencode/ai
to /home/btnt51/ai/opencode/rust/target/v2-baseline/packages/ai; node_modules/effect
to same baseline/packages/ai/node_modules/effect; node_modules/@types/bun to same
baseline/packages/ai/node_modules/@types/bun. Verify lstat/is_symlink and canonical
existing exacttarget; no dependency-store writes/install. ln-sfn does not replace directory.
Own package private:true,type:module,name:bedrock-credential-rotation-test, script
typecheck="bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json".
tsconfig strict:true,noEmit:true,skipLibCheck:true,target:ESNext,module:Preserve,
moduleResolution:Bundler,types:[bun],lib:[ESNext,DOM,DOM.Iterable],include:[runner.ts].
Strict bun run typecheck from OWNED directory. Explicit ast.parse complete owned
launcher and Bun.Transpiler({loader:"ts"}).transformSync complete runner text, no
target imports/evaluation. Persist stages argv/cwd/inputhashes/stdout/stderr/exit/
timestamps before assertions, positive receipt refs/hashes in readiness.

## Owned environment/HTTP

Create own empty credentials/config files; before facade actual process bindings
AND identical ConfigProvider.fromEnv({env:bindings}):
AWS_SHARED_CREDENTIALS_FILE=<owned absolute empty credentials>;
AWS_CONFIG_FILE=<owned absolute empty config>;
AWS_EC2_METADATA_DISABLED=true;
AWS_CONTAINER_CREDENTIALS_FULL_URI=http://127.0.0.1:<port>/credentials;
AWS_CONTAINER_AUTHORIZATION_TOKEN=ROTATION_CONTAINER_AUTH.
Accepted driver cleanenv excludes inherited AWS/profile/webidentity/SSO/proxycredentials;
HOME/APPDATAabsent; never assign HOME/CODEX_HOME.
Real Bun serve127.0.0.1port0, capture/narrow number and integer1..65535.
Only GET /credentials, noquery, Authorization ROTATION_CONTAINER_AUTH; ordinarySDK
headers allowed. Persist every request beforeasserts. Response1 HTTP200JSON
{"AccessKeyId":"ROTATE_ACCESS_A","SecretAccessKey":"rotation-secret-A","Token":"ROTATE_SESSION_A","Expiration":"2099-01-01T00:00:00Z"};
response2 substitutes ROTATE_ACCESS_B/rotation-secret-B/ROTATE_SESSION_B, sameexpiry.
Any thirdrequest/othermethod/path/query fails; neverforwardtraffic.

## Two public applications

```ts
const model = AmazonBedrock.configure({auth:"sigv4",region:"us-west-2",baseURL:origin}).model("amazon.nova-pro-v1:0")
const auth = model.route.auth
const input: Auth.AuthInput = {request:{},method:"POST",url:`${origin}/probe`,body:'{"rotation":"probe"}',headers:Headers.fromInput({authorization:"OLD","x-rotation-keep":"KEEP"})}
```
No apiKey/staticcredentials/profile; never reconstruct definition. One real
Effect.scoped, same auth.apply(input).pipe(Effect.result) twice sequentially,
provide ConfigProvider.ConfigProvider via fromEnv({env:bindings}). Beforeeachcall
record model.route.auth===auth; no SDK-object inspection. Never send input /probe.
Expect Success, content-type application/json, x-rotation-keep KEEP, x-amz-date real
YYYYMMDDTHHMMSSZ, respectiveA/B securitytoken/accesskey, cumulativecaptures1/2.
Authorization exact AWS4-HMAC-SHA256 Credential=<key>/<date>/us-west-2/bedrock/aws4_request,
SignedHeaders=host;x-amz-date;x-amz-security-token;x-rotation-keep, Signature=64lowerhex.
Success serialize Object.fromEntries(Object.entries(outcome.success)), no redactingtoJSON.
Unexpectedfailure publictag/message/authenticationreason tag/message only, no cause/stack.
Await inside yielded Effect.tryPromise/promise, notplain generator. Cleanupfinalizers
consume typedfailure, return no typedfailure, retaincleanup errors; outerExitcapturesdefects.

## Independent signature oracle (owned Python stdlib hashlib/hmac)

Use returned x-amz-date dateTime/datefirst8, captured host127.0.0.1:<port>, expected
A/B secret/token, exact body UTF8 {"rotation":"probe"}. Canonical headertext:
```text
host:<host>
x-amz-date:<dateTime>
x-amz-security-token:<token>
x-rotation-keep:KEEP
```
Canonical request newline-join of POST, /probe, emptyquery, aboveheadertext plus
oneterminalnewline, exactsignedheaderlist, lowercaseSHA256(body). Scope
<date>/us-west-2/bedrock/aws4_request. Stringtosign newlinejoin AWS4-HMAC-SHA256,
dateTime,scope,lowercaseSHA256(canonicalrequest). Derive HMAC-SHA256 keys from
"AWS4"+secret successively date,us-west-2,bedrock,aws4_request; finalHMAC over
stringtosign equals returnedsignature. Do not use signer dependency for expectedvalue.
This establishes twofixedsyntheticsignatures, notcompleteSigV4/remoteAWSvalidity.

## Child records/cleanup

result.json:
```text
{schemaVersion:1,kind:"BEDROCK_CREDENTIAL_ROTATION",case:"BEDROCK_ROTATION",pid,
sameAuthDefinition:[true,true],
applications:[{name:"initial"|"rotated",startedAtEpochMs,completedAtEpochMs,
outcome:{status:"Success",headers:string-record}|{status:"Failure",error:sanitized-public-error},requestsSoFar:1|2}][2],
requests:[{sequence:1|2,receivedAtEpochMs,method,path,query,headers:string-record,
response:{status:200,body:exactsyntheticcredentialobject,completedAtEpochMs}}][2],
receiver:{port,stopStartedAt:UTCISO,stoppedAt:UTCISO,
refusal:{startedAt:UTCISO,observedAt:UTCISO,code:"ECONNREFUSED"}},
operationError:null|ErrorRecord,cleanupError:null|ErrorRecord,cleanupErrors:ErrorRecord[],completedAt:UTCISO}
ErrorRecord={stage,name,message,code:string|null}
```
Call2starts aftercall1settles. Request1completes beforeapplication1complete;
request2starts aftercall2start andcompletes beforecall2complete. No expirywaitneeded.
lifecycle.jsonl one {event:"before-app-disposal",at:UTCZ,pid} immediatelybeforeactual
scopedteardown, one after-app-disposal aftersettlement. Independentwatcher<=10s.
Always stopreceiver afterscope, real node:net.connect captured127port then
ECONNREFUSED<=3s; narrow unknown.code typeofstring. OrderendScope<=stop<=refusal<=complete.
Guarantee cleanup with separate primary/cleanuperrors.

## Accepted helpers and parent

Complete PUBLIC API/schema /home/btnt51/ai/opencode/specs/rust-m0r3-xai-browser-migration-public-supplement-v1d.md.
Only generic functions, notmigration/Console/EXTERNALcase-specificvalidators.
LOCAL /home/btnt51/ai/opencode/rust/e2e/tests/local-discovery/launcher.py
SHA46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460;
EXTERNAL /home/btnt51/ai/opencode/rust/e2e/tests/external-initial/test_adapter.py
SHA77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c;
Console /home/btnt51/ai/opencode/rust/e2e/tests/opencode-device-lifecycle/launcher.py
SHAfa5f79a234820df63e9cedd18f696b5fecdc5835d25bf81d303a29da6fd3f045;
ordinaryimportdependency console_oracle.py same dir
SHAeec3c3e35ca6748b06fb528e27fd02c72d14b8dfa92997c477ea850adf11f181.
Normal imports/calls only, no source/introspection/patches. Console dependency dir
on ordinary Python importpath. LOCAL proof/run_case/supervised_cleanup; EXTERNAL
watch_lifecycle/validate_markers; Console dispatch_parent_receipt.

E existingabsolutePath. R coordinatorprecreated prefix /tmp/opencode-local-external-;
R/BEDROCK_ROTATION MUSTNOTpreexist. Parent BR_OWNED_ROOT,BR_OVERALL_DEADLINE absolute
kernelmonotonic start+60 BEFOREunshare,DR_HOST_NS_*. No time namespace.
workDeadline=min(callStart+37.5,overall-15), driver allocateschild<=30s,scope<=10s.
proof(E) writesrawbeforeasserts; save returned proof.json. Raw commandvalues
ONEdict{argv,returncode,stdout,stderr}, notlists; compare sharedenvelopemetadata and
respective raw maps. All4ns differhost/ns_pid=pid1,acceptanceflags true.
Startwatchthread BEFORE run_case(E,"BEDROCK_ROTATION",workDeadline,1,owned_root=R,
child_argv=absoluteBunargv), watchesactualE/case.spawn.json andR/case/lifecycle.jsonl.
Driver copiescase/removesR; guaranteedstop/join/persistwatch
{schemaVersion:1,case:"BEDROCK_ROTATION",watcher:helper-output,completedAt} atE/case.watch.json.
Dispatch parentreceipt BEFORE normalvalidation, transparentSystemExit143/130,
ordinaryException only. Then validatewatcher/parent/copiedchildoracle; guaranteeknownRabsent.
OWNED_PROCESS.childResultPath=null expected; actualE/BEDROCK_ROTATION.evidence/result.json.
Read copiedmarkers aftercleanup, notdeletedoriginalpaths. Parentactualchild0/reaped/
matchingpositivePIDPGID/noerrors/signals,streams/copyexists,allocatedrootremoved/
actualabsence/successfulreapedremover. Exact chronology resultcomplete<=observedExit
<=childReaped<=evidenceCopied<=rootCleanup.start<=rootCleanup.complete<=remover.reaped
<=parent.complete. Never rewritetimestamps. Standalonecleanup cleanup_error vsparent
rootCleanup.error; alreadyabsent allocatedfalse/removedfalse/removernull.

CLI flags --check --attempt N --evidence ABSOLUTE_CHECKDIR and --run --attempt N
--evidence ABSOLUTE_RUNTIMEDIR --readiness ABSOLUTE_RECEIPT. Npositive, derivecurrent
names; immutable separatedirs. Checkhostsafe explicitparse/strict/links/helperhashes/
inputhashes; runmatchingPASS thenfreshproof. Normalreturn0exit0,Exception1sanitized,
SystemExit/signalsunmasked. FirstfailedrequiredstepSTOP, no genericprobes/framework.

Prior IAM publicauthority /home/btnt51/ai/opencode/specs/rust-m0r2-iam-qualification.json
SHA0eaac85604e99f23885711150318e458e25794665fb7ce4f258792acec422115,
accepted5/runtime4firstacquisitiononly; BRnewN same-definition AtoBcontainer/signing.
