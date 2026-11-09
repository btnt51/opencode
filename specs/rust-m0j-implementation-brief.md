# Implementation brief v1.2 — M0J provider/media declarations

Task M0J, requirements M0J01–06, extending M0-R1/R8. The public companion
rust-m0j-public-contract.md is normative for BOTH briefs.

M0J01 Add standalone static generator reading only immutable Git
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. No app imports, environment config,
credentials, providers or model execution.
M0J02 Exactly43 namespace exports from pinned packages/ai/src/providers/index.ts.
Inventory direct runtime value exports, same-file literal provider ID where
resolvable, source refs. Namespace facade boundary only; wildcard package
subpaths/runtime configuration remain open.
M0J03 Enumerate companion23 media declarations in22 modules (Stability has two).
Extract identities/modality/kind/unsupported fields/lifecycle/cancel method and
endpoint declarations. Resolve Fal through pinned utils/fal-queue.ts, retain helper
lineage. Dynamic values explicitly unresolved; never serialize function bodies.
M0J04 Concrete unresolved fields and remaining behavioral obligations explicit.
Stages are declarations, not runtime success/cancel/stream/resume/decode proof.
LLM codecs/continuation, complete config/auth, body/decoder/errors, model-specific
restrictions/runtime qualification stay open. CLI hierarchy/flags/aliases/defaults/
choices/errors is NEXT M0-R1 deliverable; full original scope retained.
M0J05 Exact companion CLI/canonical bytes/errors/nonmutation. Unsupported required
structures fail instead of silently dropping declarations; dynamic values remain
unresolved, not absent.
M0J06 Existing inventory/behavior/evidence/HTTP files and generators unchanged,
954IDs/4773unresolved unchanged. No native embedding/rebuild. FullM0/M2/M3 open.

Technical context: MediaProtocol inline/stream/queued forms; Fal shared queued
helper. Shared route contract POST submission,GET status/result; preparation may
make extra requests, remains opaque. AssemblyAI alone has start.prepare. Do not
import executable old generator entrypoints.

Own ONLY new rust/tools/generate-provider-media.ts, new
rust/baseline.provider-media.json, narrow rust/README.md docs in continuation.
Coordinator owns briefs/companion/ledger/status; tester dedicated tests/fixtures.
You are not alone; preserve concurrent work. No other application/native changes.
Necessary static generation/syntax/type checks permitted; root runs independent
suite and integrationchecks. Report actualcommands/counts/hashes/unresolved totals.
Checks: independent tests; focused strict/lint; existing artifactchecks; canonical
Bun check; final reviewer source completeness + bothbriefs/diff. No app corpus
rerun unless another change creates dependency.

## v1.1 independent projection and source convention

Finite independently derived public projection suffices; no second fullartifact
mirror. Tester checks all43provider identities/all23media identities,kinds,
lifecycle,unsupported values plus every supplied sentinel. Reviewer reconciles
all remaining exports/endpoints/source refs/blobbindings against pinned declarations.
Canonical encoding independently tested via specifiedkey/arrayorder (not semantic
expectations derived from generator). Value.source locates referringexpression
in owning exportedID/modelroute/protocol declaration; routefieldfirstvaluetoken,
exportedIDdeclaration exporttoken. Media.source protocolexporttoken.

Append two required limitations after existingeight, in order:
```text
migration_current_owner_ai_core_plugin_target_owner_rust_ai_bun_sdk_adapter_stage_m5
scenario_mapping_and_runtime_statuses_remain_open
```
Shared ownership AI/Core/Plugin -> Rust AI+Bun SDKadapter,M5; percapability
scenario/status/ownership qualification stillopen. StableIDs supportfuturemapping.

Coordinator supplies publicJSONprojection via OPENCODE_M0J_EXPECTED. Its keys:
media_sources (adapter->Source), provider_sentinels (namespace->module,declared_id,
id_source,namespace_source,optionalexports), endpoint_sentinels (adapter->partial
publicrecord/Valuefield expectations),blob_sentinels(path->Gitblob). These are
independently read immutabledeclarations before generatoroutput exists, not an
artifactmirror. Missingbaseline test uses ONLY coordinatoropaqueCLI path
OPENCODE_M0J_UNAVAILABLE_GENERATOR (no read/copy/sourceinspection), Bun --no-env-file.
Expected1/emptystdout/exactrequired-baselineerror/no destinationmutation. Root
prepares isolatedemptyGitroot afterproducerfreeze. No otherfixtureprerequisites.

## Opaque source-invariance operation — v1.1

Coordinator also supplies OPENCODE_M0J_MUTATED_GENERATOR, a frozen identical CLI
in an isolated Git root with the pinned objects available and substituted local
provider/media source files. Tester invokes it without reading/copying sources;
its generated output must equal the ordinary pinned artifact. This directly checks
M0J01 and does not permit mutation of the real checkout or accepted artifacts.

## v1.2 expected-data corrigendum

Production requirements/schema/CLI unchanged. IndependentGit recheck corrected
projection source metadata only: OpenAI namespace index.ts:30 (not31),Stability
index.ts:37 (not38), both packages/ai/src/providers/index.ts at pinnedcommit.
Fal18/Google20 unchanged; all23media sources,9blob hashes,provider IDs/exports and
endpoint sentinels confirmed independently. Preserve r1projection/failedrun; use
replacement projection r2 through OPENCODE_M0J_EXPECTED. No generatedartifact or
productionimplementation used as correctionoracle. Exact assertions retained.

## Portable independent oracle — v1.2 test operation

The corrected independent projection is also committed as
rust/e2e/fixtures/m0j-expected.json. OPENCODE_M0J_EXPECTED may override this default.
It contains only the independently derived public projection, never generated
artifact output. Opaque Git fixture CLI operations remain coordinator-supplied.
