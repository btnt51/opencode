# Public DTO and readiness v1a

```text
PublicFailure={_tag:Failure,error:{_tag:Integration.Authorization,message:string}}
AttemptRecord={_tag:Success,value:{attemptID:string,url:string,instructions:string,
 mode:auto,time:{created:number,expires:number}}}|PublicFailure
OAuthMaterial={type:oauth,methodID:device,access:string,refresh:string,expires:number,
 metadata:{server:string,accountID:string,email:string,orgID:string,orgName:string}}
ResolveRecord={_tag:Success,value:OAuthMaterial|null}|PublicFailure
PhaseBounds={startedAtEpochMs:integer,completedAtEpochMs:integer}
```
Onlypublicerror _tag/message; no cause/stack. Result replacements/additions:
```text
attempt:AttemptRecord|null
resolution:{valid:ResolveRecord|null,afterExpiry:ResolveRecord|null}
phaseBounds:{login:PhaseBounds|null,refresh:PhaseBounds|null}
attemptCleanup:{attemptID:string|null,startedAt:string|null,completedAt:string|null,
 result:{_tag:Success}|{_tag:Failure,error:ErrorRecord}|null}
```
Other v1resultfieldsretained. OC01/05attemptSuccess, validSuccessoriginalOAuthvalue;
afterExpiryOC01Successrotatedvalue/OC05Failurepublicrefresherror. OC02/06attemptFailure,
resolutionbothnull. OC03/04attemptSuccess+failedstatus,resolutionbothnull. Expectedbegin/
statusfailuresnotoperationError. OC01/05afterLoginexact1originalInfo, afterExpirysamevalue
expires0, afterResolveOC01rotated/OC05exactexpired. Othersnapshotsempty/active null.

ForOC01/05loginbounds startimmediatelybeforeconnect, endafterterminalsuccess/firstconfig
responsecompletion/savedreadback. Require start+3600000≤saved.expires≤end+3600000.
Refreshboundsstartbeforeoneexpiredresolve,endafterresult+storereadback; applysameformula
forsuccessfulrotation; OC05expires0 retained. Unsuccessful-login/nullphase, norefresh/nullphase.
TheseareUTCepochms, notPythonmonotonic. AcquiredcleanupID==attemptID, UTCstart/end,
resultSuccessforPASS, precedesscope-start. Noattempt→all4fieldsnull. Cleanupfailureretained
incleanupErrorsandfailscase; cancellationdoesnotremovestoredcredentials.

## Strict setup

BASE=/home/btnt51/ai/opencode/rust/target/v2-baseline.
Ownsymlinksthemselvesmustexistandcanonicaltargetmatch:
@opencode/server/core/schema→BASE/packages/server/core/schema respectively;
effect→BASE/packages/server/node_modules/effect;
@types/bun→BASE/packages/server/node_modules/@types/bun.
Onlyownedscaffoldreplacement; noinstallation/storewrites.
Package private/type:module/name:opencode-device-owned-tests, script:
```json
{"typecheck":"bun /home/btnt51/ai/opencode/node_modules/@typescript/native-preview/bin/tsgo.js --noEmit -p tsconfig.json"}
```
tsconfig.compilerOptions strict/noEmit/skipLibCheck true,targetESNext,modulePreserve,
moduleResolutionBundler,types[bun],lib[ESNext,DOM,DOM.Iterable]; include[runner.ts].
Coordinator bun run typecheck fromowneddir. NoSelf-runchecks beforecompletefreeze.

## Immutable operations

Positive--attemptN determinesallpaths:
specs/evidence/rust-m0r3-opencode-device/strictN.json andhelper-reuseN.json;
attemptN/<stage>.json,attemptN/readiness.json;
/tmp/opencode-device-lifecycle/story1-006/attemptN/runtime/.
Readiness/runtime separated; no overwrite/deletepreviousattempts.
ExecutedStageReceipt:
```text
kind:opencode-device-stage,attempt:N,stage:string,verdict:PASS|FAIL,
exit_code:integer,exitCode:integer,exitSignal:null|string,timedOut:boolean,executed:boolean,
startedAt:string,completedAt:string,argv:string[],cwd:string,
inputHashes:{relativeOwnedPath:sha256},stdout:string,stderr:string
```
Persistbeforeassertion. Strictbindsrunner/package/tsconfighashesandactualcompilerexecution.
Reuseexplicitlyoriginpath/hash,executedfalse. Readinessbindsallownedinputs/helpers/stages/
strict/helperreusehashes. RunrequiresmatchingN/PASS/currenthashesbeforeproof/targets.

Verifiedhelpers/probe:
EXTERNALtest_adapter.py77ef877a0ead367bb6166970a7a139ff3fc9f6fcba6aa5b9e8d895e578d02e3c;
LOCALlauncher.py46b1a570b8eb679e4ef89c9a5f56a972c74a28015a44643c964fd91204f9c460;
externaladapter-regression8.json091f4c6d011fc366930e92a65e4b29f572584adb931624c120ae305adf4d55fc.
Keepv1selectedAPIs/45-270-300limits/scope10/actualreceiverTCP/processcleanup. Noextra
provider cases/newgenericframework. Publicv1baddsparentdeadline/sanitizedstrictreceipt.

## Child CLI handoff (frozen before gates)

`/home/btnt51/.bun/bin/bun --no-env-file run <absolute runner.ts> OC01`
(single positional case). Accepted base supplies OPENCODE_TEST_ROOT=<owned root>.
Runner uses root/case/{cwd,home,config,data,cache,state,tmp,bin,logs,repos}, empty
config/config.json, chdir(cwd), then imports Original. Writes root/case/result.json
and lifecycle.jsonl. Base copies case files to evidence/<case>.evidence/ and writes
evidence/<case>.spawn.json and evidence/<case>.parent.json. Watch those exact paths.
`external.load_driver()` returns the accepted LOCAL module: use its proof/run_case/
supervised_cleanup, and EXTERNAL's watch_lifecycle/validate_markers/validate_parent.
