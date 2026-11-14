# Anthropic pair — implementation brief v1.2

Analyst original_plan_contract. Independent tasks/budgets attempt1/14 each:
M0.32.r01.provider-anthropic.config-coverage and
M0.32.r01.provider-anthropic-compatible.config-coverage. ANT01–06 checked separately;
shared source/QA/review overhead only. Coordinator owns docs/data under
specs/rust-m0r2-anthropic-config-*, matching evidence, two counters/rows/short notices.
Production NONE. Pin3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a; preserve11guards,
prior3profiles,193parent statuses43/58/92,M030/65,matrix968/1/969.
No imports/config/effects/API/actual environment/credentials/recordings/network/models/
tests. First failedcheck STOP peraffected leaf,sharedsetup failure affects both.

ANT01: exact public field/type index with accepted declaration pointers. Native Config:
apiKey/auth/baseURL/headers/generation/providerOptions/http; Compatible adds provider,
requires baseURL. Native Settings: apiKey/authToken/baseURL/headers/body plus protocol
options/openkeys; Compatible adds provider,requires baseURL. Typed auth/key and key/token
alternatives exclusive. Common Generation maxTokens/temperature/topP/topK/frequencyPenalty/
presencePenalty/seed/stop; HTTP body/headers/query.
Protocol options contextManagement/thinking/effort/service_tier/serviceTier/metadata/
container/inference_geo/inferenceGeo/cache_control/cacheControl/output_config/outputConfig.
Publish full nested public shapes/pointers (thinking budget aliases/display/block binding,
compaction edits/trigger,metadata/container/cache/output); forwarding does not prove wire support.

ANT02: Native default provider anthropic,base https://api.anthropic.com/v1. Compatible
provider default anthropic-compatible,requires nonfalsy baseURL; custom provider selects
factory/model identity. Both route/protocol anthropic-messages; modelID unchanged.
Declared deferred path /messages?beta=true iff request model.provider exactly anthropic,
otherwise /messages; version-header declaration anthropic-version2023-06-01.
Native {} is symbolic default success,no credential load. Empty native/compatible base
fails ProviderConfigurationError/tag ProviderConfiguration,message
"Anthropic-compatible providers require a baseURL",provider selected identity.
Missing Compatible base is untyped guard case. Compatible {provider:"",baseURL:"https://fixture.example/v1"}
keeps empty factory identity,then .model("fixture-model") throws ordinary Error
"Route.model(anthropic-messages) requires a provider". Provider anthropic on Compatible
selects beta path despite namespace. Native extra provider cannot override its identity.

ANT03: Direct Config preserves generation/options/http/headers,controls endpoint/auth
and fixed native or selected compatible provider. Extra id/metadata/transport/compact
may alter descriptor; preserve compact-presence/metadata-provider rules. Extra endpoint
cannot replace configured base. Settings removes apiKey/authToken/baseURL/body/headers,
plus provider for Compatible; EVERY other key goes only inside providerOptions.
Copy headers/body. Contrast generation.temperature0,http.old,providerOptions.marker,
body.new: Settings nested generation/http/providerOptions stay options,HTTP body new;
no generation temperature0 or old HTTP default. No factory thinking/effort defaults;
protocol max_tokens32000/transition effort high remain downstream.

ANT04: Native explicit auth wins;otherwise lazy option→ANTHROPIC_API_KEY on failure,
render x-api-key. Compatible explicit auth wins;otherwise option-only x-api-key,no env
fallback. Settings authToken selects bearer,no key fallback,empty token fails deferred.
Both defined key/token (including empty) throw ProviderConfigurationError/tag
ProviderConfiguration/provider selected identity, native message
"Anthropic apiKey cannot be combined with authToken",compatible message
"Anthropic-compatible apiKey cannot be combined with authToken". Key/token check in
Settings occurs before baseURL validation,so conflict wins even with empty base.
Use valid required Compatible base in every other dispatch/auth fixture.

ANT05: conditional generic Core config/model/template/filter proof; legacy @ai-sdk/anthropic
maps native,not Compatible. Non-key Core credentials become authToken for both. No
Anthropic-specific ProviderPlugins entry found; generic ingestion still applies.
Common removal headers/extraBody/useCompletionUrls/appName/appUrl/api_keys/compatibility,
headers/extraBody translation then existing target overlay only for recognized rewrite;
Compatible direct module must not inherit unproven alias/rewrite/import availability.

ANT06: complete finite source-config components only after per-profile QA PASS/review CLEAR.
No auth lifecycle/catalog/model selection/wire/runtime/fullr01/M0.32 acceptance. Name real
mandatory gaps; no new Original run merely to repeat adequate source proof.

ANT01 v1.2 clarification: enabled-thinking declares two input forms
{type:"enabled",budgetTokens:number,...optionalThinkingFields} and
{type:"enabled",budget_tokens:number,...optionalThinkingFields}. No strict XOR,
rejection/priority when both aliases supplied, or unknown-key rejection is established
by those declarations. Collision/decoder behavior belongs to protocol validation/lowering,
not this source-config acceptance. Auth/key and key/token never-alternatives and eager
Settings conflict guard remain separate, mandatory contracts.
