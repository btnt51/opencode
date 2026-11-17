---
title: 'Эпик1, история1-005: initial provider/SDK loading boundary'
type: chore
created: '2026-11-17'
status: complete
baseline_commit: 724615ba53fb452697d654a4f758d400a1547566
route: dispatch
review_loop_iteration: 1
context:
  - '{project-root}/specs/rust-m0r2-external-initial-tester-brief-v1a.md'
  - '{project-root}/specs/rust-m0r2-external-initial-public-operation-v1.md'
  - '{project-root}/specs/rust-m0r2-external-initial-public-operation-v1a.md'
  - '{project-root}/specs/rust-m0r2-external-initial-public-clarification-v1b.md'
---

<frozen-after-approval reason="user authorized all Epic1 stories and delegated necessary decisions">

## Intent

**Problem:** После принятых DIRECT,ADC,IAM,LOCAL остаются пять initial SDK/helper
contexts. Прежние loading contracts K и CG/AV/bootstrap N не наблюдали эти outcomes.

**Approach:** Двенадцать fresh Core application случаев: настоящий Cohere,owned
file:// factory success/errors,unsupported dispatch и пять OAuth begin/cancel.
Переиспользовать принятый processdriver через публичный API; thin wrapper добавляет
live scopewatchdog,EXTERNAL resultvalidator и readiness. Затем продолжить весь эпик.

## Boundaries & Constraints

**Always:** EX01–06,publicv1/v1a/v1b,fixed12cases. Настоящая registration/SDK/API,
fresh process/graph/root,private loopback namespaces,owned synthetic inputs. Scope10,
child60/call75/native720/overall750 seconds; actual exit/reap/root removal и полные
records до assertions. Newstrict/ownparse/threeUNIT_PROBEs/currentreadiness/isolated
operation/canonical/review; firstunexpectedfailedgateSTOP. ExistingLocal unchanged,
accepted hash-bound driver/cleanup proof reused. Budget1/14 after reconciliation.

**Never:** Cloud/token exchange,authorizationURL fetch,browser/modelcalls,SDK/global/
FS/clock mocks,dependency-store mutation or Local source edits. Универсальная per-site
N,cache/lifecycle/platform или весь M0.55/.56/r02/M0.32 не принимаются этим leaf.

## I/O & Edge-Case Matrix

| Cases | Operation | Observable result |
| --- | --- | --- |
| COHERE | first genuine language construction | cohere.chat/command-r-plus/v3 |
| FACTORY_OK | actual owned module/factory/language | 1/1/1 counters,owned.external/model/v3 |
| NO_EXPORT/NONCALLABLE/MISSING/THROWS | actual loader/factory failure | InitError/directproviderID,exactcounters |
| DISPATCH_UNSUPPORTED | plainexistingfile URL | InitError,zeroevaluation |
| fiveAUTH cases | begin/local404/cancel/TCP refusal | returnedmetadata,onecallbackresource,5intentional404 |

SDK cases0listeners,OAuth1callback; no fabricated Localtwoport requirement.
20broaderowners and otherprovider-sites K/composed retain scopes.

</frozen-after-approval>

## Code Map

- Paired specs/rust-m0r2-external-initial-*brief-v1a.md; publicoperationsv1/v1a/v1b.
- rust/e2e/tests/external-initial/: tester-owned runner,ownedmodulefixtures,thin
  wrapper/watchdog/adapter,probes,package/type/importlinks.
- AcceptedLocalAPI is read-only dependency; sourcehash46b1a570… and cleanup6 receipt.
  OWNED_PROCESS suppliesprocess/finalization; ownwrapperadds scopes/results/readiness.
- specs/evidence/rust-m0r2-external-initial/: source20bindings/checks/runtime/review.
- Sharedledger andepicexecutionoverlay: current4/174,next1-005.

## Tasks & Acceptance

- [x] Genuine typed runner executes12publiccases,records actual counters/outcomes/
  OAuth resources and correctly placed disposal markers on success/failure.
- [x] Owned fixtureJS actually records evaluation/factory/language/model calls;
  parse before target,no installedSDK modification.
- [x] Thinwrapper uses only documented unchangeddriverAPI plus concurrent10s
  watcher,ownresultadapter and fresh immutable readiness/runtime.
- [x] Three realPython UNIT_PROBEs validate normal/watchdog/malformed adapters;
  acceptedLocal cleanup proof reusedonlyexactbindings.
- [x] Newstrict/parse/probes/readiness/isolatedoperation/canonical/publicverdict/
  affectedreview CLEAR; source/private cause/stack leakage prohibited.
- [x] Qualification/status/ledger/progress/localcommit; continueall174stories.

Acceptance: fixed12 outcomes andfactorycounts match,allnormalcallback404/refusal,
actualgraphscope/copy/exit/reap/rootorder recorded with separateerrors. No generation/
remote authorization/tokenexchange. Allgates/review beforeacceptingfiveinitialfamilies.

## Implementation Notes

No task/alias/matchingartifactGit history; oldloading/bootstrap/relatedbudgets preserved.
20source/reusebindings+baseline3c50f3… verified source-gate1. NewOriginal justifiedonly
namedfiveinitialoutcomes; acceptedLocal processAPI reusedwithoutreading source by
publictesters. APIloading/metadatahash allowed,not function introspection.

## Spec Change Log

v1a fixesdriver reuse/watchdog/results/counter schema; v1b puts startfinalizer inside
both location/applicationproviders soactualdisposal is measured. Nooraclechange.

## Review Triage Log

## Design Notes

Expected factory errors are successful test outcomes,not unexpectedoperationfailure.
Core/provider identity vs returnedSDKprovider strings remain separate. Otherdeferred
provider sites stayK; no five-case genericfixture universalclaim. Livewatchdog runs
whileblockingdriver; postexitpairvalidation alone insufficient.

## Verification

Coordinatoronly aftercomponentfreeze: own strict; Pythonadapterprobes/AST;BunTS/JS
parse; own host-safe readiness withstageproof; isolated12case witness;rootbunruncheck;
independentpublicverdict andfinalreview. FirstfailureSTOP;exactpassinginputreuse only.

## Execution checkpoint — attempt2

Attempt1 unsuccessful: missing package typecheck script, no compiler/target executed.
Inputs losslessly retained in evidence/attempt1-stopped-inputs/*.gz with archive manifest.
Paired v1c settles public base-parent return shape and consolidates completion of
runner/adapter/probes. Attempt2 reserved; both owners complete inputs before gates.

## Execution checkpoint — attempt4

Attempt2 strict failed on owned Effect link layout and incorrect public Attempt field.
Root recheck v1d corrected public API to attempt.url, uniform answers, guaranteed
cancellation and exact pinned imports. v1e parameterized operation identity and
host-safe transpiler parsing. Attempt3 strict passed (54.125s); three real controller
regressions failed before readiness/Original operation. v1f corrects probe root prefix,
copied child completion ordering and adapter schema/URL validation. Attempt4 reserved;
strict4 explicitly reuses unchanged typed hashes and actual strict3 receipt. Runtime
not yet executed. All failed inputs preserved as lossless gzip archives.

## Final verification and review

Functional attempt7 passed before the later formatting gate: fresh strict56.798s,3/3adapter tests13.204s,current readiness,
12/12native98.967s,canonical7.653s,independent public PASS and final CLEAR. All12children
exit0/reaped/rootsremoved;5callback404/cancel/refusal pairs, scopeMax288ms. Reviewer
verified48qualificationrefs/25sourcebindings and actual package-based Cohere callback/
deferred path. Twenty broader owners and downstream limits remain. Six failed attempts
and partial native5/6 preserved; source-only final r02 aggregate is next, then allr03
leaves and the remaining epic. No push.

## Post-review formatting checkpoint

Attempt7 ends unsuccessful on git diff --cached --check: redundant Python EOF blank
line and authentic log whitespace. Functional/native7/public/review remain valid;
provisional candidate preserved. Attempt8 reserved for EOF-only correction, AST/input
equivalence, lossless log archival, fresh host gates and affected review; no newOriginal.

## Final acceptance8

Fresh strict8 PASS56.085s,3/3probes13.1s,readiness8,canonical8 PASS6.949s andgit-format8
PASS. Exact EOF-only AST/input proof justifies runtime7 reuse without anotherOriginal
execution. Both authentic canonical stdout logs preserved losslessly asgzip. Affected
review CLEAR8 verifies52references, nineunchangedinputs andarchive integrity. Accepted
attempt8/14, runtime7. Epic5/174; source-only r02 aggregate next, thenremainingstories.
