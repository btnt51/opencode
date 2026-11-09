# Public contract v1.2 — M0J provider/media declarations

Normative for both paired briefs. Default rust/baseline.provider-media.json,
resolved from generator location. Relative --output resolves from invocationcwd.
Every key below required, ordered, no additional keys:

```text
Root: {schema_version:1,baseline_commit:"3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a",
providers:Provider[],media:Media[],sources:Blob[],unresolved:Unresolved[],
limitations:string[],declaration_enumeration_complete:true,
behavior_qualified:false,full_m0_complete:false}
Source:{path:string,line:positiveinteger}
Blob:{path:string,blob:string}
Value:{value:string|null,resolution:"literal"|"dynamic"|"absent",source:Source|null}
Provider:{id:string,namespace:string,module:string,declared_id:Value,
exports:string[],source:Source}
Media:{id:string,adapter_id:string,export_name:string,
modality:"image"|"video"|"speech"|"transcription",kind:"inline"|"stream"|"queued",
provider_id:string,base_url:Value,start_path:Value,status_path:Value,result_path:Value,
cancel_path:Value,lifecycle:string[],cancel_method:"POST"|"PUT"|"DELETE"|null,
unsupported:string[],source:Source,helper_sources:Source[]}
Unresolved:{owner_id:string,field:string,reason:"dynamic_declaration",source:Source}
```

IDs provider:<Namespace> / media:<adapter_id>. Provider.source locates namespace
export, media.source exported protocol. Sourcepaths Git-relative with /,
lines1-based. sources includes each consulted immutableblob once, exactGitblob IDs.
Exports directly declared runtimevalues includingnamespaces/namedruntime reexports;
exclude type-only. No objectmember/star expansion; required unresolved star fails.
Providerdeclared_id is exportedid resolved via samefile stringconstants/literals/
ProviderID.make; otherexpressions dynamic; no exportedid=>absent.
Endpointvalues: literals, samefileconstants, fullystring templates; explicitly
imported relative stringconstants may resolve via immutableblobs. Never evaluate
functions/request/token/model expressions. Dynamic null/nonnullsource +exactlyone
unresolved record. Absent null/nullsource/no unresolved. Literal string/nonnullsource/
no unresolved. Inline/stream status/result/cancel absent. Queuedstatus/result are
present declarations even dynamic. base_url/start_path associated exportedmodelroute,
including separate Stability upscale route. Defaults only, not universalruntimeURL.
Missing unsupported=>[]; preserve declarationarrayorder. Fal inherits lifecycle/
cancel fromhelper, own unsupported authoritative. Functionbodies never serialized.

Canonical UTF8 JSON.stringify(document,null,2) semantics,oneLF. Providers/media
sort ID, sources path, unresolved(owner_id,field,source.path,source.line), exports
uniquelexical, helper_sources(path,line). Direct lexicalstrings,no locale. Preserve
lifecycle/unsupported order. Fixed limitations in this exactorder:

```text
provider_configuration_auth_and_model_selection_unqualified
provider_wildcard_subpaths_not_enumerated
llm_protocol_serialization_streaming_tools_usage_continuation_unqualified
media_request_body_response_decoder_and_error_semantics_unqualified
media_model_dependent_restrictions_unqualified
media_stream_poll_resume_cancel_runtime_behavior_unqualified
cli_commands_flags_aliases_defaults_choices_and_errors_next
legacy_plugins_platforms_and_remaining_m0_obligations_open
```

Exactly43 namespace IDs:
```text
Alibaba Anthropic AnthropicCompatible AmazonBedrock AmazonBedrockMantle
AssemblyAI Azure Baseten BlackForestLabs Cartesia Cerebras CloudflareAIGateway
CloudflareWorkersAI DeepInfra Deepgram DeepSeek ElevenLabs Fal Fireworks Google
GoogleVertex GoogleVertexChat GoogleVertexMessages GoogleVertexResponses Groq
Meta MiniMax Mistral Moonshot OpenAI OpenAICompatible OpenAICompatibleResponses
OpenCodeZen OpenRouter Replicate Runway Stability TogetherAI TypeSafeAI
VercelAIGateway XAI ZAI ZAICodingPlan
```

Exactly23media adapters, default export protocol except stability-upscale uses
upscaleProtocol. ProviderIDs confirmed independently in expectedfixture, never
infer ambiguousfields byspelling. Modality follows suffix(images=>image).

| Adapter | Kind | Unsupported in declaration order |
| --- | --- | --- |
| assemblyai-transcription | queued | — |
| bfl-images | queued | — |
| cartesia-speech | stream | instructions |
| deepgram-speech | stream | voice,language,instructions,timestamps |
| deepgram-transcription | inline | prompt,speakers |
| elevenlabs-speech | stream | instructions |
| fal-images | queued | — |
| fal-video | queued | n,durationSeconds,references |
| google-images | inline | mask,size,format |
| google-speech | stream | instructions,speed,timestamps |
| google-transcription | stream | prompt,speakers |
| google-video | queued | — |
| meta-images | inline | mask,aspectRatio,seed |
| openai-images | stream | aspectRatio,seed |
| openai-speech | stream | language,timestamps |
| openai-transcription | stream | speakers |
| replicate-images | queued | images,mask,n,size,aspectRatio,seed,format |
| runway-video | queued | n |
| stability-images | inline | size,mask |
| stability-upscale | queued | n,size,aspectRatio,mask |
| xai-images | inline | mask,size,seed,format |
| xai-video | queued | n,seed,negativePrompt |
| zai-images | inline | images,mask,n,aspectRatio,seed,format |

stability-upscale provider stability/modalityimage; BFL providerblack-forest-labs.
Lifecycle inline:[body,response]; stream:[body,frames,initial,step,finish]; queued:
[start,status,result], inserting start.prepare immediately after start ONLY
AssemblyAI, appendcancel ONLY Falimages/video(PUT),Replicate(POST),Runway(DELETE).
Otherscancel_method null. Fal helper_sources nonempty; others[] (lifecycle
lineage only, not everyutility dependency). Queued declares POSTstart/GETstatus/result
through sharedroutecontract; no HTTPbehaviorqualification. Defaults examples:
OpenAIimagesbase https://api.openai.com/v1,startdynamic(generation/editselection);
Deepgramspeechbase https://api.deepgram.com,start /v1/speak. Falstartmodeldependent,
status/result/cancel token-dependent: dynamic. Do not collapse Stabilityupscale.

## CLI

bun --no-env-file rust/tools/generate-provider-media.ts [--check] [--output <path>]
(Equivalent bun run invocation permitted with --no-env-file.) Options eitherorder,
onceeach. Outputvalue nonempty/notstarting-. Rejectpositional/unknown/duplicate/
--help. Successfulwrite/check exit0,emptystdout/stderr. Checknever writes; write
atomicreplace,nevercreate missingparents. Failure emptystdout,one exactstderrLF:

| Condition | Exit | Stderr |
| --- | --- | --- |
| Invalid arguments | 2 | error: usage: generate-provider-media.ts [--check] [--output <path>] |
| Required baseline unavailable | 1 | error: required baseline Git data unavailable |
| Unsupported/malformed required declaration | 1 | error: invalid baseline declaration |
| Check missing | 1 | error: artifact missing: <path> |
| Check drift | 1 | error: artifact differs: <path> |
| Other check read failure | 1 | error: cannot read artifact: <path> |
| Write failure | 1 | error: cannot write artifact: <path> |

<path> exactprovidedargument,default rust/baseline.provider-media.json. Precedence:
argumentvalidation,immutableextraction,destination. Existingbytes preserved onerror,
no siblingtemp leftover. Coordinator supplies independent publicexpecteddata before
tester starts; never derive expectations from newgenerator output. Source invariance
and missingbaseline fixtures are coordinator-owned opaque operations, not permission
for tester to read/copy production files. Full M0/scenario/owner/behavior obligations
remain open for every declaration not yet given qualified publicscenario evidence.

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
