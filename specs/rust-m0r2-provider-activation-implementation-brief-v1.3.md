# Implementation brief v1.3 — provider activation

Task `M0.32.r02.activation`, AV01–06, shared attempt3/14. Production NONE.
Coordinator owns this specs prefix/evidence/counter/atomic leaf; tester owns only
`rust/e2e/tests/provider-activation/`, including launchers, fixture and artifacts.
No other work may be reverted. Reviewer receives both briefs/final diff/evidence.

AV01: Eligibility differs from definition existence. Shared precedence: disabled
veto → sourceConnection mismatch veto → enabled → connection present → auto fallback
only without explicit integrationID and matching integration. Config provider entries
set enabled, with no Config activation field. GET definition200 is not list eligibility.

AV02: Real public Provider/Integration/Credential/Bus component, memory SQLite and
owned Location. Public editor registers six definitions with no models:
av-d disabled/av-int; av-e enabled/av-int; av-a auto/av-int;
av-i auto/implicit with no matching integration; av-m auto/explicit av-missing;
av-b enabled/av-int/sourceConnection env AV_A.
One integration av-int declares env [AV_A,AV_B]. None→A→onlyB→none yields sets
{e,i}→{e,i,a,b}→{e,i,a}→{e,i}; all six definitions/get(d) remain defined.
Real node dependencies, no functional mocks/replacements except public owned paths,
Location binding, database memory configuration.

AV03: Real full ServerProcess; seven phases from public oracle. Each phase list GET
and definition GETs for alibaba/google-vertex/amazon-bedrock, all200. F0/F2/F6 all
three auto/absent. F1 DASHSCOPE key makes Alibaba auto/present. F3 Alibaba Config entry
makes it enabled/present without key. F4 empty Config plus GOOGLE_CLOUD_PROJECT enables
Vertex; F5 project cleared plus AWS_PROFILE enables Bedrock. Others auto/absent.
F3–F6 full Config replacement→reload204→GETs. F3 name AV Alibaba.

AV04: Metadata/list paths only; no credential acquisition, provider/model calls,
SDK factory/auth apply/refresh/ADC/IAM/gcloud or credential files. Source predicates
for other provider-specific branches remain K from applicability map; representative N
is not a claim all namespaces or remote-provider readiness were executed.
CG5 accepted Config/catalog N and Alibaba editor N are reused as context, neither
previously observed eligibility, hence these two complementary bounded operations.

AV05: Parse only enumerated ownTS bytes before execution. Then one actual private
user/mount/PID/net namespace with fresh lo-only/local-route preflight; no fallback.
Two sequential child Bun tests, separate /tmp roots outside repo, exact clean env
before imports/owned XDG/TMPDIR/OPENCODE_TEST_HOME, no HOME/CODEX_HOME assignment.
Component120s, server240s, each scope close10s. Child process/root/listener cleanup
observed; no source/dependency writes/install. First failure ends attempt, cleanup only.

AV06: Save actuals before assertions; labelled public actual/expected diagnostics;
first failure retained separately from cleanup. Tester plan first and verdict by
message, no production/old helper reads or raw trace disclosure. Source K/expected
existing tests distinct from N; independent tester PASS and reviewer CLEAR required.
Only bounded GAP-ACTIVATION closes; r02/M0.32 partial, M0 30/65, parents43/58/92,
CLI968/1/969. No product status inflation or prior-budget resets.

Private primary locators (never send to tester): P/core/src/provider.ts:359–380,
412–419,209–220,296–304; server/src/handlers/provider.ts; schema/src/provider.ts;
core/src/config/plugin/provider.ts:67; plugin/provider/amazon-bedrock.ts:5–13,35–39;
plugin/provider/google-vertex.ts:46–60. P pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Existing core/test/plugin/provider-google-vertex.test.ts and provider-amazon-bedrock.test.ts
supply expectations, not new executed observations. Exact public signatures/layers
are in the matching tester brief and are part of this settled contract.

## Analyst operational clarification v1.1 — same AV01–06

ServerProcess.start<never,never>(options) needs only Scope; no extra Layer. Returned
address.port builds origin; shutdown waits, not dispose. All HTTP inside scoped
Effect.promise; actual outer scope release closes server. Config replacement uses
awaited complete JSON file write, authenticated POST reload204, then GETs, with no
private Config API. Exact public pattern added to test-operation; requirements unchanged.

## Analyst v1.3 — same AV01–06, attempt3

Preserve unsuccessful2; zero Original children executed. Mandatory
[public operation v1.3](rust-m0r2-provider-activation-test-operation-v1.3.md)
clarifies valid lo local/broadcast routes, first-failure ownership, full root-finally,
post-exit actual timestamp validation, bounded waits, named prerequisite errors and
own helper signature consistency. Per-phase fresh reads/schema/child TCP probe already
exist; do not rebuild them. Expected matrices/source rules unchanged. Reservation3
precedes edits; affected parse-only gates precede one sequential target. First failure STOP.

AV05 clarification: component start marker must precede program AND provided-Layer
release. Exact public pipe order in operation v1.3; server unchanged. Evidence:
pinned Effect internal/layer.ts:8–22 and internal/effect.ts:3962–3967.
