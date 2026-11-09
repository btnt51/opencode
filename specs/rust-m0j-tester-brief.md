# Public tester brief v1.2 — M0J provider/media declarations

Task M0J, requirements M0J01–06. Plan first. Read ONLY this brief, normative
rust-m0j-public-contract.md and coordinator-supplied independent expected data.
Public interface: bun --no-env-file rust/tools/generate-provider-media.ts
[--check] [--output <path>]. Blackbox CLI tests only, no appAPI.

M0J01 Fixedbaseline, independent of invocationcwd, applicationenv, installedprovider
packages and workingtree provider/media files.
M0J02 Exactly43unique namespaceprovider records; exportedidentifiers/declaredIDs/
opaque source locators match independent expecteddata.
M0J03 Exactly23media records:6inline,8stream,9queued; exactcompanion identities,
stage sets,prepare/cancel/unsupported distinctions. Fal helperlineage nonempty;
stability-upscale distinct.
M0J04 Dynamic: null with explicitstate and matchingunresolvedentry. Missingoptional:
absent state. No bodies/credentials/environmentvalues or runtimesuccessclaims.
M0J05 Byte-deterministic; missing/drift check read-only. Invalidarguments failbefore
baseline/output. Failures preserve existing destination/no temporaryoutput.
M0J06 Acceptedartifacts unchanged; declaration enumeration only,fullM0 incomplete.

Examples: default writesartifact silently; --output '/tmp/media inventory.json'
writes there; --check validates silently. --output --check,duplicate/unknown
options => exactusageerror. One changedbyte => drift1,preserve changedfile.

Own ONLY rust/e2e/test_m0j_provider_media.py and rust/e2e/fixtures/m0j-*.
You are not alone; preserve others. No productionsource reads/searches,
introspection, generatedoutput-to-fixture copying or acceptedartifact mutation.
Source locators are opaqueexpecteddata, no permission to inspect targets.
Coordinator supplies independentfixture before implementationoutput used.
Pythonstdlib/Bun/Git/pinnedGit database only. OPENCODE_REPO absolutecheckout,
OPENCODE_BUN actualexecutable. From rust/:
OPENCODE_REPO=<checkout> PYTHONPATH=e2e python3 -m unittest -v test_m0j_provider_media
Root runs tests; authorAST/syntax only. Test canonical bytes,freshoutput,all23
lifecycle identities,dynamic/absent,optionorder/errors,missing/drift/read/write
failures and nonmutation. Missingbaseline uses coordinatoropaqueCLI fixture in
emptyGitroot; never read/copy productiontool or alter real objectdatabase.
Independent expectedfixture details are settled before authoring; ask missing
publiccontract questions through coordinator. Sharedworkspace is not strictOS
source isolation.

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
